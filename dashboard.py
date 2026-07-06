#!/usr/bin/env python3
"""
Dashboard: Web-based visualization of sensor data and anomalies from blockchain.
"""

import json
import os
import time
from flask import Flask, render_template, jsonify
try:
    from query import BlockchainQuery
except ImportError:
    print("Warning: Could not import BlockchainQuery. Dashboard may not function properly.")
    BlockchainQuery = None
from datetime import datetime
import threading
import time

app = Flask(__name__)
DASHBOARD_PORT = int(os.getenv("DASHBOARD_PORT", 5001))  # Default to 5001 to avoid AirPlay conflict
if BlockchainQuery:
    query_client = BlockchainQuery()
else:
    query_client = None
    print("Warning: BlockchainQuery not available. Dashboard will show empty data.")

# In-memory cache for dashboard data
dashboard_data = {
    "logs": [],
    "anomalies": [],
    "stats": {
        "total_logs": 0,
        "total_anomalies": 0,
        "normal_count": 0,
        "last_update": None
    }
}

def update_dashboard_data():
    """Periodically update dashboard data from blockchain."""
    global dashboard_data
    
    if not query_client:
        print("Query client not available. Dashboard data will not be updated.")
        return
    
    while True:
        try:
            # Query all logs
            logs = query_client.query_all_logs()
            anomalies = query_client.query_all_anomalies()
            normal = [log for log in logs if not log.get("is_anomaly", False)]
            
            dashboard_data = {
                "logs": logs,
                "anomalies": anomalies,
                "stats": {
                    "total_logs": len(logs),
                    "total_anomalies": len(anomalies),
                    "normal_count": len(normal),
                    "last_update": datetime.now().isoformat()
                }
            }
            
            print(f"Dashboard data updated: {len(logs)} logs, {len(anomalies)} anomalies")
        except Exception as e:
            print(f"Error updating dashboard data: {e}")
        
        time.sleep(10)  # Update every 10 seconds

@app.route('/')
def index():
    """Main dashboard page."""
    return render_template('dashboard.html')

@app.route('/api/data')
def get_data():
    """API endpoint to get all dashboard data."""
    return jsonify(dashboard_data)

@app.route('/api/anomalies')
def get_anomalies():
    """API endpoint to get only anomalies."""
    return jsonify({
        "anomalies": dashboard_data["anomalies"],
        "count": len(dashboard_data["anomalies"])
    })

@app.route('/api/stats')
def get_stats():
    """API endpoint to get statistics."""
    return jsonify(dashboard_data["stats"])

@app.route('/api/logs')
def get_logs():
    """API endpoint to get all logs."""
    return jsonify({
        "logs": dashboard_data["logs"],
        "count": len(dashboard_data["logs"])
    })

if __name__ == "__main__":
    # Start background thread to update data
    update_thread = threading.Thread(target=update_dashboard_data, daemon=True)
    update_thread.start()
    
    # Initial data load
    if query_client:
        try:
            logs = query_client.query_all_logs()
            anomalies = query_client.query_all_anomalies()
            normal = [log for log in logs if not log.get("is_anomaly", False)]
            
            dashboard_data = {
                "logs": logs,
                "anomalies": anomalies,
                "stats": {
                    "total_logs": len(logs),
                    "total_anomalies": len(anomalies),
                    "normal_count": len(normal),
                    "last_update": datetime.now().isoformat()
                }
            }
        except Exception as e:
            print(f"Error loading initial data: {e}")
    
    print(f"Starting dashboard server on http://localhost:{DASHBOARD_PORT}")
    print("Note: If port 5000 was in use, using port 5001 instead")
    app.run(host='0.0.0.0', port=DASHBOARD_PORT, debug=True)

