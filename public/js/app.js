// public/js/app.js

const API_BASE = 'http://127.0.0.1:8000/api';
let fleetData = [];
let activeAlerts = [];
let chartInstances = {};
let selectedDevice = null;
let ws = null;

// Colors for charts
const COLORS = {
    temperature: '#ef4444', // Red
    pressure: '#3b82f6',    // Blue
    vibration: '#f59e0b',   // Amber
    power_draw: '#10b981',  // Green
    flow_rate: '#8b5cf6'    // Purple
};

// --- Initialization ---
async function init() {
    updateClock();
    setInterval(updateClock, 1000);
    
    // Initial fetch to paint the screen
    await fetchFleetData();
    await fetchAlerts();
    
    // Connect to WebSocket for real-time updates
    connectWebSocket();
    
    setupEventListeners();
}

function updateClock() {
    const now = new Date();
    document.getElementById('clock').textContent = now.toLocaleTimeString();
}

function connectWebSocket() {
    ws = new WebSocket('ws://127.0.0.1:8000/ws');
    
    ws.onmessage = (event) => {
        const msg = JSON.parse(event.data);
        
        if (msg.type === 'readings') {
            msg.payload.forEach(r => {
                // Update specific DOM element on the card
                const el = document.getElementById(`val-${r.device_id}-${r.metric}`);
                if (el) el.textContent = r.value.toFixed(1);
                
                // Update chart if detail panel is open for this device
                if (selectedDevice === r.device_id) {
                    const chartId = `chart-${r.metric}`;
                    if (chartInstances[chartId]) {
                        const chart = chartInstances[chartId];
                        chart.data.labels.push(new Date(r.timestamp).toLocaleTimeString());
                        chart.data.datasets[0].data.push(r.value);
                        
                        // Keep only last 60 points on screen to match old limit
                        if (chart.data.labels.length > 60) {
                            chart.data.labels.shift();
                            chart.data.datasets[0].data.shift();
                        }
                        chart.update('none');
                    }
                }
            });
        } else if (msg.type === 'refresh_alerts') {
            fetchAlerts();
        } else if (msg.type === 'alert') {
            const existingIdx = activeAlerts.findIndex(a => a.id === msg.payload.id);
            if (existingIdx >= 0) {
                activeAlerts[existingIdx] = msg.payload;
            } else {
                activeAlerts.push(msg.payload);
            }
            
            if (msg.payload.severity === 'critical') {
                showToast(`CRITICAL: ${msg.payload.device_id} - ${msg.payload.message}`);
            }
            updateOverviewStats();
            renderDeviceGrid(); // Re-render to update card colors
            renderAlertFeed();
        } 
        else if (msg.type === 'resolved') {
            activeAlerts = activeAlerts.filter(a => a.id !== msg.payload.id);
            updateOverviewStats();
            renderDeviceGrid(); // Re-render to update card colors
            renderAlertFeed();
        }
    };
    
    ws.onclose = () => {
        document.getElementById('system-heartbeat').className = 'pulse-indicator offline';
        document.getElementById('system-status-text').textContent = 'Disconnected';
        setTimeout(connectWebSocket, 1000); // Reconnect loop
    };
    
    ws.onopen = () => {
        document.getElementById('system-heartbeat').className = 'pulse-indicator healthy';
        document.getElementById('system-status-text').textContent = 'Active';
    };
}

function setupEventListeners() {
    document.getElementById('close-panel').addEventListener('click', () => {
        document.getElementById('detail-panel').classList.remove('open');
        selectedDevice = null;
    });
    
    // Manual Injector
    document.getElementById('inject-btn').addEventListener('click', async () => {
        const deviceId = document.getElementById('inject-device').value;
        const metric = document.getElementById('inject-metric').value;
        const val = parseFloat(document.getElementById('inject-value').value);
        
        if (isNaN(val)) {
            showToast("Error: Please enter a valid number");
            return;
        }
        
        const payload = [{
            device_id: deviceId,
            metric: metric,
            value: val,
            timestamp: new Date().toISOString()
        }];
        
        try {
            await fetch(`${API_BASE}/ingest`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload)
            });
            showToast(`Injected ${val} into ${deviceId} ${metric}`);
        } catch (e) {
            showToast("Error injecting data");
        }
    });
}

function populateInjectorDropdown() {
    const select = document.getElementById('inject-device');
    if (!select) return;
    const currentVal = select.value;
    select.innerHTML = '';
    
    fleetData.sort((a, b) => a.device_id.localeCompare(b.device_id)).forEach(d => {
        const option = document.createElement('option');
        option.value = d.device_id;
        option.textContent = d.device_id;
        select.appendChild(option);
    });
    if (currentVal) select.value = currentVal;
}

// --- Data Fetching ---
async function fetchFleetData() {
    try {
        const res = await fetch(`${API_BASE}/devices`);
        fleetData = await res.json();
        
        // Check stale data
        const now = new Date();
        fleetData.forEach(d => {
            if (d.last_seen) {
                const lastSeen = new Date(d.last_seen);
                const diffSecs = (now - lastSeen) / 1000;
                if (diffSecs > 10) d.status = 'offline';
            }
        });
        
        updateOverviewStats();
        renderDeviceGrid();
        populateInjectorDropdown();
    } catch (e) {
        console.error("Failed to fetch fleet data", e);
        document.getElementById('system-heartbeat').className = 'pulse-indicator offline';
        document.getElementById('system-status-text').textContent = 'Disconnected';
    }
}

async function fetchAlerts() {
    try {
        const res = await fetch(`${API_BASE}/alerts`);
        const newAlerts = await res.json();
        
        // Check for new critical alerts to toast
        const newCritical = newAlerts.filter(a => 
            a.severity === 'critical' && 
            !activeAlerts.find(old => old.id === a.id)
        );
        
        newCritical.forEach(a => showToast(`CRITICAL: ${a.device_id} - ${a.message}`));
        
        activeAlerts = newAlerts;
        updateOverviewStats();
        renderDeviceGrid();
        renderAlertFeed();
    } catch (e) {
        console.error("Failed to fetch alerts", e);
    }
}

// --- Rendering ---
function updateOverviewStats() {
    document.getElementById('system-heartbeat').className = 'pulse-indicator healthy';
    document.getElementById('system-status-text').textContent = 'Active';
    
    const total = fleetData.length;
    let healthy = 0, warning = 0, critical = 0;
    
    fleetData.forEach(d => {
        // Find highest severity alert for this device
        const deviceAlerts = activeAlerts.filter(a => a.device_id === d.device_id);
        const hasCritical = deviceAlerts.some(a => a.severity === 'critical');
        const hasWarning = deviceAlerts.some(a => a.severity === 'warning');
        
        // ALERTS ALWAYS TAKE PRIORITY over offline status.
        // A machine with a critical alert that is also offline is MORE dangerous, not less.
        if (d.status === 'maintenance') {
            d.ui_status = 'maintenance';
        } else if (hasCritical) {
            critical++;
            d.ui_status = 'critical';
        } else if (hasWarning) {
            warning++;
            d.ui_status = 'warning';
        } else if (d.status === 'offline') {
            d.ui_status = 'offline';
        } else {
            healthy++;
            d.ui_status = 'healthy';
        }
    });
    
    document.getElementById('stat-total').textContent = total;
    document.getElementById('stat-healthy').textContent = healthy;
    document.getElementById('stat-warnings').textContent = warning;
    document.getElementById('stat-critical').textContent = critical;
}

function renderDeviceGrid() {
    const grid = document.getElementById('device-grid');
    grid.innerHTML = '';
    
    // Sort: Fixed alphabetical order (e.g., CU-001, CU-002...)
    fleetData.sort((a, b) => {
        return a.device_id.localeCompare(b.device_id);
    });
    
    fleetData.forEach(d => {
        const card = document.createElement('div');
        card.className = `device-card status-${d.ui_status || 'healthy'}`;
        card.onclick = () => openDeviceDetail(d.device_id);
        
        card.innerHTML = `
            <div class="device-header">
                <div>
                    <div class="device-name">${d.name}</div>
                    <div class="device-type">${d.type.replace('_', ' ')}</div>
                </div>
                <div class="pulse-indicator ${d.ui_status || 'healthy'}"></div>
            </div>
            <div id="metrics-${d.device_id}">
                <small style="color:var(--text-muted)">Click to view telemetry</small>
            </div>
        `;
        grid.appendChild(card);
        
        // Fetch latest readings just for the card mini-view (limit 10 to ensure we get all distinct metrics)
        fetch(`${API_BASE}/devices/${d.device_id}/readings?limit=10`)
            .then(res => res.json())
            .then(data => {
                const metricsDiv = document.getElementById(`metrics-${d.device_id}`);
                metricsDiv.innerHTML = '';
                Object.keys(data).forEach(metric => {
                    // data[metric] is an array, [0] is the newest reading for that specific metric
                    const val = data[metric][0]?.y.toFixed(1) || '--';
                    metricsDiv.innerHTML += `
                        <div class="metric-row">
                            <span class="metric-name">${metric.replace('_', ' ')}</span>
                            <span class="metric-value" id="val-${d.device_id}-${metric}">${val}</span>
                        </div>
                    `;
                });
            });
    });
}

function renderAlertFeed() {
    const feed = document.getElementById('alert-feed');
    const badge = document.getElementById('alert-badge');
    
    const unacked = activeAlerts.filter(a => !a.acknowledged_at);
    badge.textContent = unacked.length;
    if(unacked.length > 0) {
        badge.style.background = 'var(--color-critical)';
    } else {
        badge.style.background = 'var(--bg-panel)';
    }
    
    if (activeAlerts.length === 0) {
        feed.innerHTML = '<div class="empty-state">No active alerts. System healthy.</div>';
        return;
    }
    
    feed.innerHTML = '';
    activeAlerts.forEach(a => {
        const timeAgo = Math.round((new Date() - new Date(a.updated_at)) / 1000);
        let timeStr = timeAgo < 60 ? `${timeAgo}s ago` : `${Math.floor(timeAgo/60)}m ago`;
        
        const isAcked = !!a.acknowledged_at;
        
        const el = document.createElement('div');
        el.className = `alert-item ${a.severity}`;
        if(isAcked) el.style.opacity = '0.5';
        
        el.innerHTML = `
            <div class="alert-header">
                <span class="alert-device">${a.device_id}</span>
                <span class="alert-time">${timeStr}</span>
            </div>
            <div class="alert-message">${a.message}</div>
            ${!isAcked ? `<button class="ack-btn" onclick="acknowledgeAlert(${a.id})">Acknowledge</button>` : '<span>✓ Acked</span>'}
        `;
        feed.appendChild(el);
    });
}

async function acknowledgeAlert(id) {
    await fetch(`${API_BASE}/alerts/${id}/acknowledge`, { method: 'POST' });
    await fetchFleetData();
    fetchAlerts();
}

function showToast(msg) {
    const container = document.getElementById('toast-container');
    const toast = document.createElement('div');
    toast.className = 'toast';
    toast.textContent = msg;
    container.appendChild(toast);
    setTimeout(() => toast.remove(), 5000);
}

// --- Detail Panel & Charts ---
async function exitMaintenance(deviceId) {
    await fetch(`${API_BASE}/devices/${deviceId}/maintenance/exit`, { method: 'POST' });
    showToast(`Removed ${deviceId} from maintenance mode.`);
    await fetchFleetData();
    fetchAlerts(); // Immediately fetch fresh alerts
    if (selectedDevice === deviceId) {
        document.getElementById('exit-maintenance-btn').style.display = 'none';
    }
}

function openDeviceDetail(deviceId) {
    selectedDevice = deviceId;
    document.getElementById('detail-title').textContent = `${deviceId} Telemetry`;
    
    const device = fleetData.find(d => d.device_id === deviceId);
    
    // Add Exit Maintenance button if not exists
    const header = document.querySelector('.panel-header');
    let exitBtn = document.getElementById('exit-maintenance-btn');
    if (!exitBtn) {
        exitBtn = document.createElement('button');
        exitBtn.id = 'exit-maintenance-btn';
        exitBtn.className = 'ack-btn';
        exitBtn.style.marginRight = '1rem';
        exitBtn.style.background = 'var(--color-accent)';
        exitBtn.textContent = 'Exit Maintenance';
        header.insertBefore(exitBtn, document.getElementById('close-panel'));
        
        exitBtn.addEventListener('click', () => {
            if (selectedDevice) exitMaintenance(selectedDevice);
        });
    }
    
    if (device && device.status === 'maintenance') {
        exitBtn.style.display = 'inline-block';
    } else {
        exitBtn.style.display = 'none';
    }
    
    document.getElementById('detail-panel').classList.add('open');
    updateDeviceDetail(deviceId);
}

async function updateDeviceDetail(deviceId) {
    if (deviceId !== selectedDevice) return; // Panel changed
    
    const res = await fetch(`${API_BASE}/devices/${deviceId}/readings?limit=60`);
    const data = await res.json();
    
    const container = document.getElementById('detail-content');
    
    // Create chart containers if they don't exist
    Object.keys(data).forEach(metric => {
        const chartId = `chart-${metric}`;
        if (!document.getElementById(chartId)) {
            const wrapper = document.createElement('div');
            wrapper.className = 'chart-container';
            wrapper.innerHTML = `
                <h3 style="margin-bottom:1rem; text-transform:capitalize;">${metric.replace('_', ' ')}</h3>
                <canvas id="${chartId}" height="150"></canvas>
            `;
            container.appendChild(wrapper);
        }
        
        renderChart(chartId, metric, data[metric]);
    });
}

function renderChart(chartId, metric, dataPoints) {
    // dataPoints is {x: iso_string, y: value} (ordered newest to oldest from DB, we need oldest to newest for chart)
    const sortedData = [...dataPoints].reverse();
    
    const labels = sortedData.map(d => new Date(d.x).toLocaleTimeString());
    const values = sortedData.map(d => d.y);
    
    if (chartInstances[chartId]) {
        chartInstances[chartId].data.labels = labels;
        chartInstances[chartId].data.datasets[0].data = values;
        chartInstances[chartId].update('none'); // Update without animation for smooth streaming
    } else {
        const ctx = document.getElementById(chartId).getContext('2d');
        chartInstances[chartId] = new Chart(ctx, {
            type: 'line',
            data: {
                labels: labels,
                datasets: [{
                    label: metric,
                    data: values,
                    borderColor: COLORS[metric] || '#fff',
                    borderWidth: 2,
                    pointRadius: 0,
                    tension: 0.4 // Smooth curves
                }]
            },
            options: {
                responsive: true,
                animation: false,
                scales: {
                    y: { 
                        beginAtZero: true,
                        grid: { color: 'rgba(255,255,255,0.1)' },
                        ticks: { color: '#94a3b8' }
                    },
                    x: {
                        grid: { display: false },
                        ticks: { color: '#94a3b8', maxTicksLimit: 5 }
                    }
                },
                plugins: {
                    legend: { display: false }
                }
            }
        });
    }
}

// Start
init();

// Reset System Button
document.addEventListener('DOMContentLoaded', () => {
    const resetBtn = document.getElementById('reset-system-btn');
    if (resetBtn) {
        resetBtn.addEventListener('click', async () => {
            if (confirm("Are you sure you want to completely wipe all telemetry and alert data?")) {
                await fetch(`${API_BASE}/reset`, { method: 'POST' });
                window.location.reload(); // Refresh the page to start clean
            }
        });
    }
});
