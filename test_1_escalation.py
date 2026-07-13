import requests
import time
from datetime import datetime, timezone

API_URL = "http://127.0.0.1:8000/api/ingest"
DEVICE_ID = "CU-003"
METRIC = "temperature"

print("==================================================")
print("TEST 1: 5-TICK ESCALATION")
print("==================================================")
print("Sending 5 consecutive WARNING readings (e.g., 30.0°C).")
print("Expected behavior: The first 4 should be WARNING, the 5th should automatically escalate to CRITICAL.")
print("-" * 50)

# The Warning threshold for CU temperature is 35.0, Critical is 45.0
warning_temp = 38.0 

for i in range(1, 7):
    now = datetime.now(timezone.utc).isoformat()
    payload = [{
        "device_id": DEVICE_ID,
        "metric": METRIC,
        "value": warning_temp,
        "timestamp": now
    }]
    
    try:
        requests.post(API_URL, json=payload)
        print(f"Tick {i}: Sent {warning_temp}°C. Check the dashboard (or terminal) for the alert severity.")
    except Exception as e:
        print(f"Error: {e}")
        break
        
    # Slowed down to 3 seconds so you can watch the dashboard react
    time.sleep(3)

print("-" * 50)
print("Test 1 complete.")
