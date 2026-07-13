import requests
import time
from datetime import datetime, timezone

API_URL = "http://127.0.0.1:8000/api/ingest"
DEVICE_ID = "PMP-002"
METRIC = "vibration"

print("==================================================")
print("TEST 2: ERRATIC SPIKES (NO ESCALATION)")
print("==================================================")
print("Sending a pattern of Spike -> Normal -> Spike -> Normal.")
print("Expected behavior: The dashboard turns Amber (Warning) and STAYS Amber.")
print("It should NEVER escalate to CRITICAL (Red).")
print("-" * 50)

# The Warning threshold for Pump vibration is 6.0, Normal is ~2.0
normal_vib = 2.0
spike_vib = 6.5

for i in range(1, 11): # 10 ticks
    now = datetime.now(timezone.utc).isoformat()
    
    # Alternate between spike and normal
    current_val = spike_vib if i % 2 != 0 else normal_vib
    
    payload = [{
        "device_id": DEVICE_ID,
        "metric": METRIC,
        "value": current_val,
        "timestamp": now
    }]
    
    try:
        requests.post(API_URL, json=payload)
        status = "SPIKE" if current_val == spike_vib else "NORMAL"
        print(f"Tick {i}: Sent {current_val} ({status})")
    except Exception as e:
        print(f"Error: {e}")
        break
        
    time.sleep(1)

print("-" * 50)
print("Test 2 complete.")
