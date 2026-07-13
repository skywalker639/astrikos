import requests
import time
from datetime import datetime, timezone

API_URL = "http://127.0.0.1:8000/api/ingest"

# We will target PMP-002 and intentionally overheat it
DEVICE_ID = "PMP-002"
METRIC = "temperature"

print(f"Starting Critical Condition Test Script for {DEVICE_ID} {METRIC}...")
print("Normal temperature is ~40.0°C. Critical threshold is 70.0°C.")
print("Injecting data every 1 second...")
print("-" * 50)

# Start at normal temperature
current_temp = 40.0

while True:
    now = datetime.now(timezone.utc).isoformat()
    
    # Create the payload structure that the API expects
    payload = [{
        "device_id": DEVICE_ID,
        "metric": METRIC,
        "value": round(current_temp, 2),
        "timestamp": now
    }]
    
    try:
        response = requests.post(API_URL, json=payload)
        
        # Analyze what just happened
        if current_temp >= 70.0:
            status = "🚨 CRITICAL BREACH!"
        elif current_temp >= 50.0:
            status = "⚠️ WARNING BREACH"
        else:
            status = "✅ Normal"
            
        print(f"Sent: {current_temp:.1f}°C | Status: {status}")
        
    except requests.exceptions.ConnectionError:
        print("Error: Could not connect to the API. Is the server running?")
        break

    # Increase the temperature aggressively by 2.5 degrees per tick
    current_temp += 2.5
    
    # Pause for 1 second before sending the next reading
    time.sleep(1)

    # Stop the script automatically once it gets extremely hot
    if current_temp > 85.0:
        print("-" * 50)
        print("Test complete! The dashboard should now be screaming in Red.")
        break
