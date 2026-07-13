# server/analysis/thresholds.py

# Definitions of what metrics are expected per device type,
# and their absolute warning/critical thresholds.

DEVICE_TYPES = {
    'cooling_unit': {
        'metrics': ['temperature', 'power_draw', 'vibration'],
    },
    'pump': {
        'metrics': ['pressure', 'flow_rate', 'vibration', 'temperature'],
    }
}

THRESHOLDS = {
    'cooling_unit': {
        'temperature': {'warning': 35.0, 'critical': 45.0, 'zero_valid': False},
        'power_draw':  {'warning': 15.0, 'critical': 20.0, 'zero_valid': True},
        'vibration':   {'warning': 5.0,  'critical': 8.0,  'zero_valid': True}
    },
    'pump': {
        'pressure':    {'warning': 20.0, 'critical': 10.0, 'zero_valid': False, 'direction': 'down'}, # drops are bad
        'flow_rate':   {'warning': 50.0, 'critical': 25.0, 'zero_valid': False, 'direction': 'down'},
        'vibration':   {'warning': 6.0,  'critical': 10.0, 'zero_valid': True},
        'temperature': {'warning': 50.0, 'critical': 70.0, 'zero_valid': False}
    }
}

def get_thresholds(device_type: str, metric: str):
    return THRESHOLDS.get(device_type, {}).get(metric, {})
