import time
import random
import math
import requests
from datetime import datetime, timezone

API_URL = "http://127.0.0.1:8000/api/ingest"
TICK_INTERVAL = 3.0 # seconds

DEVICES = {
    'CU-001': {'type': 'cooling_unit'},
    'CU-002': {'type': 'cooling_unit'},
    'CU-003': {'type': 'cooling_unit'},
    'PMP-001': {'type': 'pump'},
    'PMP-002': {'type': 'pump'},
    'PMP-003': {'type': 'pump'}
}

BASELINES = {
    'cooling_unit': {
        'temperature': {'base': 22.0, 'noise': 0.5},
        'power_draw':  {'base': 12.0, 'noise': 0.2},
        'vibration':   {'base': 2.0,  'noise': 0.1}
    },
    'pump': {
        'pressure':    {'base': 50.0, 'noise': 1.0},
        'flow_rate':   {'base': 100.0,'noise': 2.0},
        'vibration':   {'base': 3.0,  'noise': 0.2},
        'temperature': {'base': 35.0, 'noise': 1.0}
    }
}

class Simulator:
    def __init__(self):
        self.tick_count = 0
        
    def generate_normal_reading(self, device_id, metric, config):
        val = config['base'] + random.gauss(0, config['noise'])
        
        # Occasional transient spike (2% chance) - The system should filter this out!
        if random.random() < 0.02:
            val += random.choice([-1, 1]) * (config['noise'] * 15) 
            
        return max(0.0, val) # Prevent negative values

    def apply_scenarios(self, device_id, metric, val, tick_count):
        """Inject failures into the data stream cyclically"""
        
        # We'll use a 120-tick cycle (6 minutes) so scenarios happen, peak, and recover
        cycle_tick = tick_count % 120
        
        # Scenario 1: Gradual Bearing Wear on PMP-001
        # Normal for 20 ticks, wears down until tick 60, then "repaired" (resets to 0)
        if device_id == 'PMP-001':
            if 20 < cycle_tick <= 60:
                if metric == 'vibration':
                    val += (cycle_tick - 20) * 0.15 # Rises to +6.0
                elif metric == 'temperature':
                    val += (cycle_tick - 20) * 0.5 # Temp also rises due to friction
                    
        # Scenario 2: Sudden Coolant Leak on CU-002
        # Normal for 60 ticks, sudden leak, repaired at tick 90
        if device_id == 'CU-002':
            if 60 < cycle_tick <= 90:
                if metric == 'temperature':
                    val += (cycle_tick - 60) * 0.8 # Rises fast!
            
        # Scenario 3: Sensor Glitch/Stuck on CU-003
        # Intermittent zero readings between ticks 40 and 80
        if device_id == 'CU-003':
            if 40 < cycle_tick <= 80:
                if metric == 'power_draw':
                    if cycle_tick % 5 == 0:
                        val = 0.0 # Drops to 0 intermittently
                    
        return max(0.0, val)

    def run(self):
        print("Starting Simulator...")
        while True:
            self.tick_count += 1
            payload = []
            now = datetime.now(timezone.utc).isoformat()
            
            for dev_id, dev_info in DEVICES.items():
                # Missing Data Edge Case: 1% chance a device skips a tick entirely
                if random.random() < 0.01:
                    print(f"[Sim] Skipped tick for {dev_id}")
                    continue
                    
                dev_type = dev_info['type']
                metrics_config = BASELINES[dev_type]
                
                for metric, config in metrics_config.items():
                    val = self.generate_normal_reading(dev_id, metric, config)
                    val = self.apply_scenarios(dev_id, metric, val, self.tick_count)
                    
                    reading = {
                        "device_id": dev_id,
                        "metric": metric,
                        "value": round(val, 2),
                        "timestamp": now
                    }
                    payload.append(reading)
                    
            # Out of order / duplicate Edge Case: duplicate a random reading 5% of the time
            if payload and random.random() < 0.05:
                payload.append(random.choice(payload))
                
            try:
                response = requests.post(API_URL, json=payload)
                print(f"Tick {self.tick_count}: Sent {len(payload)} readings. DB Inserted: {response.json().get('inserted')}")
            except Exception as e:
                print(f"Connection failed: {e}")
                
            time.sleep(TICK_INTERVAL)

if __name__ == "__main__":
    sim = Simulator()
    sim.run()
