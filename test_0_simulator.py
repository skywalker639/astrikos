import sys
import os
import time

# Ensure the root directory is in sys.path
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

print("==================================================")
print("TEST 0: FULL FLEET SIMULATOR")
print("==================================================")
print("Starting the background fleet simulator.")
print("This will pump continuous healthy background data into the API.")
print("Press Ctrl+C to stop.")
print("-" * 50)

from simulator.main import Simulator

if __name__ == '__main__':
    sim = Simulator()
    try:
        sim.run()
    except KeyboardInterrupt:
        print("\nSimulator stopped.")
