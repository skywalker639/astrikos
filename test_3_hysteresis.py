import requests
import time
from datetime import datetime, timezone

API_URL = "http://127.0.0.1:8000/api/ingest"
DEVICE_ID = "CU-001"
METRIC = "temperature"

print("==================================================")
print("TEST 3: 5-TICK RESOLUTION (HYSTERESIS)")
print("==================================================")
print("Step 1: Sending 1 CRITICAL reading to turn the dashboard RED.")
print("Step 2: Sending exactly 4 NORMAL readings. (Dashboard should stay RED).")
print("Step 3: Sending the 5th NORMAL reading. (Dashboard should instantly turn GREEN).")
print("-" * 50)

critical_temp = 45.0
normal_temp = 22.0

# STEP 1
now = datetime.now(timezone.utc).isoformat()
requests.post(API_URL, json=[{"device_id": DEVICE_ID, "metric": METRIC, "value": critical_temp, "timestamp": now}])
print(f"Sent CRITICAL ({critical_temp}°C).")
time.sleep(2)

# STEP 2 & 3
for i in range(1, 7):
    now = datetime.now(timezone.utc).isoformat()
    requests.post(API_URL, json=[{"device_id": DEVICE_ID, "metric": METRIC, "value": normal_temp, "timestamp": now}])
    
    if i < 5:
        print(f"Sent NORMAL tick {i}/5. Dashboard should still be RED.")
    elif i == 5:
        print(f"Sent NORMAL tick {i}/5. Dashboard should RESOLVE to GREEN right now!")
    else:
        print(f"Sent NORMAL tick {i}.")
        
    time.sleep(1)

print("-" * 50)
print("Test 3 complete.")
