import uvicorn
import sys
import os

# Ensure the root directory is in sys.path
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

if __name__ == '__main__':
    # Initialize DB
    from server.db import init_db
    init_db()
    
    print("==================================================")
    print("SentinelOps API Server is running!")
    print("Dashboard available at: http://127.0.0.1:8000/")
    print("==================================================")
    
    uvicorn.run("server.main:app", host="127.0.0.1", port=8000, log_level="warning")
