import sqlite3
import os
import datetime

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "sentinel.db")

def get_db():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    # Enable WAL mode for concurrent reads/writes
    conn.execute('PRAGMA journal_mode=WAL')
    return conn

def init_db():
    conn = get_db()
    cursor = conn.cursor()
    
    # Readings table - composite UNIQUE constraint for deduplication
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS readings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            device_id TEXT NOT NULL,
            metric TEXT NOT NULL,
            value REAL,
            timestamp TEXT NOT NULL,
            ingested_at TEXT NOT NULL,
            UNIQUE(device_id, metric, timestamp)
        )
    ''')
    
    # Devices registry
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS devices (
            device_id TEXT PRIMARY KEY,
            type TEXT NOT NULL,
            name TEXT NOT NULL,
            status TEXT DEFAULT 'healthy',
            last_seen TEXT
        )
    ''')
    
    # Alerts table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            device_id TEXT NOT NULL,
            metric TEXT,
            alert_type TEXT NOT NULL,
            severity TEXT NOT NULL,
            message TEXT NOT NULL,
            value REAL,
            threshold REAL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            resolved_at TEXT,
            acknowledged_at TEXT
        )
    ''')
    
    # Indexes for fast querying
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_readings_dev_met_time ON readings(device_id, metric, timestamp DESC)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_alerts_active ON alerts(resolved_at)')
    
    conn.commit()
    conn.close()

if __name__ == "__main__":
    init_db()
    print("Database initialized.")
