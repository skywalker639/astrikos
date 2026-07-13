# SentinelOps

A real-time equipment telemetry monitoring and predictive failure detection system.
Built for the Astrikos AI Engineering assignment.

## 🚀 Quick Start

1. Ensure Python 3.9+ is installed.
2. Install dependencies:
   ```bash
   python -m venv venv
   # Windows
   .\venv\Scripts\activate
   # Mac/Linux
   source venv/bin/activate
   
   pip install -r requirements.txt
   ```
3. Run the system (starts both the API server and the Data Simulator):
   ```bash
   python run.py
   ```
4. Open your browser to the Operator Dashboard: **http://127.0.0.1:8000/**

## 🏗️ Architecture

- **Backend**: Python + FastAPI (high performance async server)
- **Database**: Embedded SQLite with WAL mode (fast writes, deduplication logic)
- **Frontend**: Vanilla JS, HTML, CSS + Chart.js (Zero build steps, instant load)
- **Simulator**: Python script running concurrently, generating realistic edge-case data.

*Note: The original plan was Node.js, but adapted to Python based on available system dependencies while maintaining the exact same architecture and mathematical logic.*

## 🧠 Core Engineering Decisions & Edge Cases Handled

Rather than using a black-box Machine Learning model, this system uses a **layered statistical approach** for anomaly detection. This is a conscious decision: operators need to understand *why* an alert fired, and statistical math is fully transparent.

### 1. Data Ingestion Resilience
- **Deduplication**: Handled at the database level using `UNIQUE(device_id, metric, timestamp)` constraints.
- **Out-of-order data**: We store original timestamps and always query with `ORDER BY timestamp DESC`. Late-arriving data automatically slots into the correct historical position.
- **Missing Data (Gaps)**: Devices that miss ticks are flagged as "offline" after 10 seconds, but we do not immediately alert on a single missed tick (jitter).

### 2. The Alert Suppression Stack (Anti-Fatigue)
To prevent operator alert fatigue:
- **The Spike Filter (Median vs Mean)**: We use the *Median* of the last 5 readings to identify 1-tick electrical glitches. Extreme transient spikes are ignored and do not trigger alerts.
- **Z-Score Detection**: We use standard deviation to detect subtle drift and erratic vibration that absolute thresholds would miss.
- **Trend Projection (Predictive)**: We use Linear Regression to forecast where a metric will be in 60 seconds, triggering a *Predictive Warning* before a failure actually occurs.
- **Hysteresis bands**: An alert triggers at a specific threshold, but requires the value to drop significantly *below* that threshold to auto-resolve, preventing "flapping".
- **Alert Deduplication**: Ongoing anomalies update the existing alert rather than spamming a new alert every 3 seconds.

### 3. The "Zero-Value" Ambiguity
How do we know if a reading of `0` means the machine is off, or catastrophically broken?
We implement **Cross-Metric Correlation rules**: For example, a power draw of 0 is valid. But a pressure of 0 while the pump is drawing 50kW of power is a critical fault.

## 🧪 Simulated Failure Scenarios
The simulator cycles through predefined scenarios to demonstrate the detection capabilities:
1. **Gradual Bearing Wear (PMP-001)**: Vibration slowly rises. The trend projection catches it early.
2. **Sudden Coolant Leak (CU-002)**: Temperature spikes rapidly.
3. **Sensor Glitch (CU-003)**: The power sensor intermittently reports exactly 0, demonstrating the spike filter and zero-ambiguity logic.

## 🔮 Future Improvements (Not implemented due to time constraints)
- **Data Downsampling**: In production, we would need a chron job to downsample 3-second tick data into 1-minute and 1-hour averages to prevent infinite SQLite growth.
- **Authentication**: The API is currently open for the demo.
- **Seasonal Decomposition**: Detecting anomalies over 24-hour heat cycles requires more data than a 3-day demo generates.
