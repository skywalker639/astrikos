import statistics
from datetime import datetime
from server.analysis.thresholds import get_thresholds

def analyze_readings(readings, device_type, metric):
    """
    Analyzes a sorted list of readings (oldest to newest) for a specific metric.
    readings is a list of sqlite3.Row objects or dicts: [{'value': 50, 'timestamp': '...'}, ...]
    Returns a dict with analysis results or None if no anomaly.
    """
    if not readings:
        return None
        
    latest_reading = readings[-1]
    latest_val = latest_reading['value']
    
    # Check for NaN/Null which we treat as sensor fault
    if latest_val is None or latest_val != latest_val: # NaN check
        return {'type': 'SENSOR_FAULT', 'severity': 'critical', 'message': f'Sensor reported invalid data.'}

    thresholds = get_thresholds(device_type, metric)
    
    # 1. Zero-value ambiguity check
    if latest_val == 0.0 and not thresholds.get('zero_valid', True):
        # We need cross-metric correlation to know if it's off or broken,
        # but at this isolated level, a zero on a non-zero metric is a fault.
        return {'type': 'SENSOR_FAULT', 'severity': 'critical', 'message': f'Sensor reported 0.0 which is invalid for {metric}.'}

    # Need at least 5 readings for spike filtering
    if len(readings) < 5:
        return _check_absolute_thresholds(latest_val, thresholds, metric)

    # Since we implemented 5-Tick Escalation and 5-Tick Resolution, 
    # we no longer need the artificial Median "Spike Filter" that was blocking single-tick anomalies.
    # Every tick will now be evaluated by the Z-Score and Absolute Thresholds.
    # 3. Check absolute thresholds first (catastrophic failure safety net)
    abs_alert = _check_absolute_thresholds(latest_val, thresholds, metric)
    if abs_alert:
        # ESCALATION LOGIC: If it's a Warning, check if the last 5 ticks were also Warnings
        if abs_alert['severity'] == 'warning':
            consecutive = 1
            if len(readings) >= 5:
                for i in range(2, 6): # indices -2 to -5
                    if i <= len(readings):
                        prev_val = readings[-i]['value']
                        prev_alert = _check_absolute_thresholds(prev_val, thresholds, metric)
                        if prev_alert and prev_alert['severity'] in ['warning', 'critical']:
                            consecutive += 1
            if consecutive >= 5:
                abs_alert['severity'] = 'critical'
                abs_alert['message'] = f'Sustained warning! Escalated to CRITICAL: {abs_alert["message"]}'
                
        return abs_alert

    # Need at least 5 readings to establish a tiny baseline for testing
    # In production, this would be 30 or more.
    if len(readings) < 5:
        return None

    # 4. Z-Score Anomaly (Subtle drift / Erratic chaos)
    # We exclude the latest value from the baseline mean/stddev to not skew it
    baseline_vals = [r['value'] for r in readings[:-1]]
    try:
        mean = statistics.mean(baseline_vals)
        stddev = statistics.stdev(baseline_vals)
    except statistics.StatisticsError:
        stddev = 0
        
    if stddev > 0:
        z_score = abs((latest_val - mean) / stddev)
        if z_score > 3.0: # 3 sigma
            
            # ESCALATION LOGIC: Check if the last 5 ticks were ALL anomalous
            consecutive = 1
            if len(readings) >= 35:
                for i in range(2, 6): # indices -2 to -5
                    prev_val = readings[-i]['value']
                    if abs((prev_val - mean) / stddev) > 3.0:
                        consecutive += 1
                        
            if consecutive >= 5:
                return {
                    'type': 'STATISTICAL_ANOMALY',
                    'severity': 'critical',
                    'message': f'Sustained erratic behavior! Multiple consecutive anomalies detected.'
                }
            else:
                return {
                    'type': 'STATISTICAL_ANOMALY',
                    'severity': 'warning',
                    'message': f'Unusual behavior detected. Value deviates significantly from recent baseline.'
                }

    # 5. Trend Projection (Predictive)
    # Simple linear regression over last 30 points
    recent_30 = [r['value'] for r in readings[-30:]]
    slope = _calculate_slope(recent_30)
    
    # Extrapolate 20 ticks into future
    projected_val = latest_val + (slope * 20)
    proj_alert = _check_absolute_thresholds(projected_val, thresholds, metric)
    
    if proj_alert and proj_alert['severity'] == 'critical':
        return {
            'type': 'PREDICTIVE_WARNING',
            'severity': 'warning', # Warn before it gets critical
            'message': f'Trend indicates {metric} will reach critical levels soon.'
        }

    return None

def _check_absolute_thresholds(val, thresholds, metric):
    if not thresholds:
        return None
        
    direction = thresholds.get('direction', 'up')
    warn_th = thresholds.get('warning')
    crit_th = thresholds.get('critical')
    
    if direction == 'up':
        if crit_th and val >= crit_th:
            return {'type': 'THRESHOLD_BREACH', 'severity': 'critical', 'message': f'{metric} is critically high ({val:.1f}).'}
        if warn_th and val >= warn_th:
            return {'type': 'THRESHOLD_BREACH', 'severity': 'warning', 'message': f'{metric} is high ({val:.1f}).'}
    else: # down (e.g. pressure drops)
        if crit_th and val <= crit_th:
            return {'type': 'THRESHOLD_BREACH', 'severity': 'critical', 'message': f'{metric} is critically low ({val:.1f}).'}
        if warn_th and val <= warn_th:
            return {'type': 'THRESHOLD_BREACH', 'severity': 'warning', 'message': f'{metric} is low ({val:.1f}).'}
            
    return None

def _calculate_slope(y_values):
    """Calculate slope using least squares method, assuming x is evenly spaced ticks [0, 1, 2...]"""
    n = len(y_values)
    x_values = list(range(n))
    
    sum_x = sum(x_values)
    sum_y = sum(y_values)
    sum_xy = sum(x*y for x, y in zip(x_values, y_values))
    sum_xx = sum(x*x for x in x_values)
    
    denominator = (n * sum_xx - sum_x * sum_x)
    if denominator == 0:
        return 0
        
    slope = (n * sum_xy - sum_x * sum_y) / denominator
    return slope
