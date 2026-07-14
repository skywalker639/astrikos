# SentinelOps: Intelligent Telemetry & Anomaly Detection

**SentinelOps** is an advanced, real-time telemetry monitoring and anomaly detection platform. It is designed to ingest high-throughput sensor data (temperature, pressure, vibration, etc.) from industrial hardware, analyze it on the fly using statistical models, and provide an interactive dashboard for engineers to monitor fleet health.

This project goes far beyond simple `if value > 100` thresholds. It implements a robust, stateful anomaly engine designed to handle noisy real-world data, prevent alert fatigue, and predict failures before they happen.

---

## 🛠️ Tech Stack & Architecture
- **Backend:** Python (FastAPI) for high-performance async API endpoints.
- **Database:** SQLite (Persistent) for lightweight, zero-configuration local storage of telemetry and stateful alerts.
- **Real-Time Communication:** WebSockets push live telemetry and alert state directly to the dashboard, avoiding inefficient HTTP polling.
- **Frontend:** Pure HTML/CSS/JavaScript with `Chart.js` for dynamic, real-time data visualization. No bloated frontend frameworks required.

---

## 🧠 The Anomaly Detection Engine
The core backend engine evaluates incoming telemetry streams through a multi-layered analysis pipeline.

### 1. Statistical Outlier Detection (Z-Score)
Real-world sensors often operate in different baseline ranges. Instead of relying solely on hardcoded limits, the engine uses **Z-Score Analysis** to detect relative anomalies.
- **How it works:** We maintain a rolling window of the last 60 readings for every metric. The Z-Score calculates how many standard deviations the current reading is from the historical mean.
- **The Advantage:** If a pump normally vibrates at `1.2g` but suddenly jumps to `3.5g`, the Z-Score flags it immediately as a highly unusual statistical outlier, even if `3.5g` hasn't breached a hardcoded "Critical" threshold yet. This catches subtle behavioral shifts that static thresholds miss.

### 2. Predictive Trend Analysis (Linear Regression)
Failing hardware often degrades slowly over time.
- **How it works:** We run a **Linear Regression** model over the historical data window to calculate the slope (rate of change) of the metric.
- **The Advantage:** If a cooling unit's temperature is currently `30°C` (perfectly normal), but the linear regression slope shows it is rising by `2 degrees per minute`, the engine projects this line into the future. If the projection intersects the Critical threshold within the next 10 minutes, it preemptively throws a **Predictive Warning**, allowing engineers to fix the machine *before* it actually overheats.

---

## 🚨 Intelligent Alert Management
In a factory with thousands of sensors, "Alert Fatigue" is a major problem. The system implements several strategies to ensure engineers only see what matters.

### Smart Deduplication (No Spam)
If a machine enters a Critical state, the system **does not** send a new alert for every single telemetry tick. 
- It creates a stateful Alert record in the database. 
- Subsequent critical readings silently update the `last_seen` timestamp of the existing alert.
- The UI stays clean, and notification systems (like SMS/Email) are not spammed.

### Alert Escalation
Not all warnings are created equal. An isolated 2-second warning spike might just be sensor noise.
- The engine tracks consecutive warnings. If a metric stays in the "Warning" zone for **5 consecutive ticks**, the engine realizes it is not an anomaly and automatically **Escalates** the alert to **Critical severity**. 

### Hysteresis (Flapping Prevention)
Sensors hovering right on the edge of a threshold can cause alerts to rapidly turn on and off ("flapping").
- To solve this, the engine implements **Hysteresis**. Once an alert is fired, it is not considered "Resolved" just because the metric drops back into the normal range for a single tick.
- The alert is only cleared after the engine reads **5 consecutive completely normal, safe values**. This proves the machine has actually stabilized.

---

## 🛠️ Operational Workflows

### Automated Maintenance Mode
When an engineer clicks **"Acknowledge"** on a critical alert in the dashboard, the system immediately flags that hardware as being in **Maintenance Mode**.
- **Engine Bypass:** The Anomaly Engine completely stops evaluating this machine. Engineers can physically repair the machine, pull wires, and cause massive telemetry spikes without triggering any false alarms.
- **Exit Maintenance:** Clicking "Exit Maintenance" on the dashboard instantly restores the machine to a healthy state, resolves all lingering historical alerts, and instructs the engine to begin monitoring it again.

---

## 🧪 Simulation & Testing Suites
To prove the resilience of the engine, the system includes a background fleet simulator and targeted test scripts:

- `test_0_simulator.py`: Runs continuously in the background, injecting healthy baseline data and occasional random noise to bring the dashboard to life.
- `test_1_escalation.py`: Proves the Escalation logic by injecting a sustained warning.
- `test_2_spikes.py`: Proves the Z-Score engine by injecting sudden, massive outliers.
- `test_3_hysteresis.py`: Proves the flapping-prevention logic by bouncing a metric in and out of the danger zone.
- `test_4_predictive.py`: Proves the Linear Regression model by injecting a slow, steady upward trend that triggers a predictive warning before thresholds are breached.

---

## 🚀 Quick Start & Installation

### Prerequisites
- Python 3.9+
- A modern web browser

### 1. Setup the Environment
Clone the repository and install the required dependencies:
```bash
git clone git@github.com:skywalker639/astrikos.git
cd astrikos
python -m venv venv
```

**Activate the virtual environment:**
- **Windows:** `.\venv\Scripts\activate`
- **Mac/Linux:** `source venv/bin/activate`

**Install dependencies:**
```bash
pip install -r requirements.txt
```

### 2. Run the Application
The platform consists of a backend API server (which also serves the frontend dashboard) and a background telemetry simulator.

**Start the Server:**
Open a terminal, activate your virtual environment, and run:
```bash
python run.py
```
*The dashboard is now live at [http://127.0.0.1:8000](http://127.0.0.1:8000)*

**Start the Simulator (Optional but Recommended):**
To see live data flowing into the dashboard, open a **second terminal window**, activate the virtual environment, and run the simulator:
```bash
python test_0_simulator.py
```

### 3. Run the Test Suites
With the server running, you can open additional terminal windows to run the targeted test scripts. For example, to test the Predictive Trend Engine:
```bash
python test_4_predictive.py
```
Watch the dashboard as the script injects a slowly rising temperature, and observe the engine automatically calculate the trajectory and throw a preemptive warning!

### 4. Resetting the Environment
If you inject too much crazy data and want a fresh start, simply click the red **"Reset System"** button in the top navigation bar of the dashboard. This will wipe all historical telemetry and alerts from the SQLite database, giving you a pristine environment for your next test.
