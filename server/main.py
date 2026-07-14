from fastapi import FastAPI, Request, HTTPException, BackgroundTasks, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional
import os
import sqlite3
from datetime import datetime, timezone

from server.db import get_db, init_db
from server.analysis.engine import analyze_readings
from server.alerts import handle_anomaly, check_resolutions

app = FastAPI(title="SentinelOps API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize DB on startup
@app.on_event("startup")
def startup_event():
    init_db()

# --- WebSockets ---
class ConnectionManager:
    def __init__(self):
        self.active_connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, message: dict):
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception:
                pass

manager = ConnectionManager()

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            # We don't expect messages from the client, just keep connection alive
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)

# --- Models ---
class ReadingPayload(BaseModel):
    device_id: str
    metric: str
    value: float
    timestamp: str # ISO string

# --- Ingestion Pipeline ---
@app.post("/api/ingest")
async def ingest_data(readings: List[ReadingPayload], background_tasks: BackgroundTasks):
    db = get_db()
    cursor = db.cursor()
    now = datetime.now(timezone.utc).isoformat()
    
    # 1. Store Data (Deduplication via IGNORE)
    inserted_count = 0
    for r in readings:
        try:
            cursor.execute('''
                INSERT OR IGNORE INTO readings (device_id, metric, value, timestamp, ingested_at)
                VALUES (?, ?, ?, ?, ?)
            ''', (r.device_id, r.metric, r.value, r.timestamp, now))
            
            # Update device last_seen
            cursor.execute('''
                INSERT OR IGNORE INTO devices (device_id, type, name, status, last_seen)
                VALUES (?, ?, ?, 'healthy', ?)
            ''', (r.device_id, 'pump' if 'PMP' in r.device_id else 'cooling_unit', r.device_id, now))
            
            cursor.execute('''
                UPDATE devices SET last_seen = ? WHERE device_id = ?
            ''', (now, r.device_id))
            
            if cursor.rowcount > 0:
                inserted_count += 1
        except sqlite3.Error as e:
            print(f"DB Error: {e}")
            
    db.commit()
    
    # Broadcast new readings instantly
    payload_dicts = [r.dict() for r in readings]
    await manager.broadcast({"type": "readings", "payload": payload_dicts})
    
    # 2. Trigger Analysis Asynchronously
    # We pass it to a background task so the ingestion API responds immediately
    background_tasks.add_task(run_analysis_cycle, readings)
    
    db.close()
    return {"status": "ok", "inserted": inserted_count}

async def run_analysis_cycle(new_readings: List[ReadingPayload]):
    """Runs anomaly detection on the newly updated metrics."""
    db = get_db()
    
    # We only need to analyze the specific (device, metric) pairs that just got new data
    pairs_to_analyze = set((r.device_id, r.metric) for r in new_readings)
    
    now = datetime.now(timezone.utc).isoformat()
    
    for device_id, metric in pairs_to_analyze:
        cursor = db.cursor()
        
        # Fetch device type and status
        cursor.execute('SELECT type, status FROM devices WHERE device_id = ?', (device_id,))
        dev_row = cursor.fetchone()
        if not dev_row:
            continue
            
        if dev_row['status'] == 'maintenance':
            continue # Completely ignore machines in maintenance mode!
            
        device_type = dev_row['type']
        
        # Fetch last 60 readings ORDERED BY timestamp
        cursor.execute('''
            SELECT * FROM readings 
            WHERE device_id = ? AND metric = ? 
            ORDER BY timestamp DESC LIMIT 60
        ''', (device_id, metric))
        
        # SQLite returns DESC, we need ASC for time-series analysis
        history = list(cursor.fetchall())
        history.reverse() 
        
        if not history:
            continue
            
        # Run Engine
        anomaly = analyze_readings(history, device_type, metric)
        
        # Handle Alerts
        if anomaly:
            new_alert = handle_anomaly(db, device_id, metric, anomaly, now)
            if new_alert:
                print(f"NEW ALERT: {new_alert['severity'].upper()} - {new_alert['message']}")
                await manager.broadcast({"type": "alert", "payload": new_alert})
                
        # ALWAYS check if existing alerts can be resolved (Hysteresis)
        # We pass the current anomaly type so it doesn't accidentally resolve the alert we just triggered!
        from server.analysis.thresholds import get_thresholds
        thresh = get_thresholds(device_type, metric)
        current_anomaly_type = anomaly['type'] if anomaly else None
        resolved = check_resolutions(db, device_id, metric, history, thresh, now, current_anomaly_type)
        
        if resolved:
            for r in resolved:
                print(f"ALERT RESOLVED: {device_id} {metric}")
                await manager.broadcast({"type": "resolved", "payload": r})
                    
    db.close()

# --- API Endpoints for Dashboard ---
@app.get("/api/devices")
async def get_devices():
    db = get_db()
    cursor = db.cursor()
    cursor.execute('SELECT * FROM devices')
    devices = [dict(r) for r in cursor.fetchall()]
    db.close()
    return devices

@app.get("/api/devices/{device_id}/readings")
async def get_device_readings(device_id: str, limit: int = 100):
    db = get_db()
    cursor = db.cursor()
    
    # We ignore the requested limit and hardcode to 60. 
    # This ensures that even if the user's browser has aggressively cached 
    # the old app.js (which requested limit=1), the API still returns all metrics.
    cursor.execute('''
        SELECT metric, timestamp, value 
        FROM readings 
        WHERE device_id = ? 
        ORDER BY timestamp DESC LIMIT 60
    ''', (device_id,))
    
    # Restructure into { metric_name: [{x: timestamp, y: value}] } for Chart.js
    results = {}
    for row in cursor.fetchall():
        m = row['metric']
        if m not in results:
            results[m] = []
        results[m].append({"x": row['timestamp'], "y": row['value']})
        
    db.close()
    return results

@app.get("/api/alerts")
async def get_active_alerts():
    db = get_db()
    cursor = db.cursor()
    cursor.execute('''
        SELECT * FROM alerts 
        WHERE resolved_at IS NULL 
        ORDER BY created_at DESC
    ''')
    alerts = [dict(r) for r in cursor.fetchall()]
    db.close()
    return alerts

@app.post("/api/alerts/{alert_id}/acknowledge")
async def acknowledge_alert(alert_id: int):
    db = get_db()
    cursor = db.cursor()
    now = datetime.now(timezone.utc).isoformat()
    
    # Get device_id and put it in maintenance mode
    cursor.execute('SELECT device_id FROM alerts WHERE id = ?', (alert_id,))
    alert_row = cursor.fetchone()
    if alert_row:
        device_id = alert_row['device_id']
        cursor.execute("UPDATE devices SET status = 'maintenance' WHERE device_id = ?", (device_id,))
        
    cursor.execute('''
        UPDATE alerts SET acknowledged_at = ? WHERE id = ?
    ''', (now, alert_id))
    db.commit()
    db.close()
    return {"status": "ok"}

@app.post("/api/devices/{device_id}/maintenance/exit")
async def exit_maintenance(device_id: str):
    db = get_db()
    cursor = db.cursor()
    now = datetime.now(timezone.utc).isoformat()
    
    # 1. Restore status to healthy
    cursor.execute("UPDATE devices SET status = 'healthy' WHERE device_id = ?", (device_id,))
    
    # 2. Automatically resolve any lingering alerts that drove it into maintenance
    cursor.execute('''
        UPDATE alerts 
        SET resolved_at = ? 
        WHERE device_id = ? AND resolved_at IS NULL
    ''', (now, device_id))
    
    db.commit()
    db.close()
    
    # Broadcast a 'resolved' event so the UI immediately drops them from the feed
    await manager.broadcast({"type": "refresh_alerts"})
    
    return {"status": "ok"}

@app.post("/api/reset")
async def reset_system():
    """Wipes all telemetry and alerts from the database, giving a clean slate."""
    db = get_db()
    cursor = db.cursor()
    cursor.execute("DELETE FROM readings")
    cursor.execute("DELETE FROM alerts")
    cursor.execute("UPDATE devices SET status = 'healthy'")
    db.commit()
    db.close()
    
    # Broadcast to clear frontend
    await manager.broadcast({"type": "refresh_alerts"})
    return {"status": "ok"}

# Serve Frontend
frontend_path = os.path.join(os.path.dirname(__file__), "..", "public")
if os.path.exists(frontend_path):
    app.mount("/", StaticFiles(directory=frontend_path, html=True), name="public")
