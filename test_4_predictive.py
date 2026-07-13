import requests
import time
from datetime import datetime, timezone

API_URL = "http://127.0.0.1:8000/api/ingest"
DEVICE_ID = "PMP-003"
METRIC = "temperature"

print("==================================================")
print("TEST 4: PREDICTIVE MAINTENANCE (LINEAR REGRESSION)")
print("==================================================")
print("Sending a steadily increasing temperature. It is well below the Warning threshold (50.0).")
print("Expected behavior: The Linear Regression engine calculates the slope.")
print("Once the slope becomes steep enough that it predicts a Critical failure in 20 seconds,")
print("it will instantly throw a PREDICTIVE_WARNING (Amber), even though current temp is normal!")
print("-" * 50)

# The Warning threshold is 50.0. Critical is 70.0.
# We will start at 40.0 and climb by 1.5 degrees per second.
# 1.5 degrees/sec * 20 seconds = +30.0 degrees.
# When current temp hits 40.0, the projection is 70.0. It should trigger an alert at exactly 40.0!

current_temp = 32.0 # Normal

for i in range(1, 15): 
    now = datetime.now(timezone.utc).isoformat()
    
    payload = [{
        "device_id": DEVICE_ID,
        "metric": METRIC,
        "value": current_temp,
        "timestamp": now
    }]
    
    try:
        requests.post(API_URL, json=payload)
        print(f"Tick {i}: Sent {current_temp:.1f}°C. (Still way below the 50.0 Warning threshold)")
    except Exception as e:
        print(f"Error: {e}")
        break
        
    current_temp += 1.5
    time.sleep(1)

print("-" * 50)
print("Test 4 complete. The dashboard should have flagged PMP-003 as Amber with a Trend Prediction!")
