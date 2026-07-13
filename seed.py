from server.db import get_db
from datetime import datetime, timezone

def seed_devices():
    db = get_db()
    cursor = db.cursor()
    now = datetime.now(timezone.utc).isoformat()
    
    devices = [
        ('CU-001', 'cooling_unit'),
        ('CU-002', 'cooling_unit'),
        ('CU-003', 'cooling_unit'),
        ('PMP-001', 'pump'),
        ('PMP-002', 'pump'),
        ('PMP-003', 'pump'),
    ]
    
    for d_id, d_type in devices:
        cursor.execute('''
            INSERT OR IGNORE INTO devices (device_id, type, name, status, last_seen)
            VALUES (?, ?, ?, 'healthy', ?)
        ''', (d_id, d_type, d_id, now))
        
    db.commit()
    db.close()
    print("Database seeded with default devices!")

if __name__ == '__main__':
    seed_devices()
