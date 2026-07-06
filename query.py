#!/usr/bin/env python3
"""
Query: Fetches logged data from Hyperledger Fabric blockchain (CouchDB world state).

Reads from two logical collections:
  - ALL_DATA     — every sensor reading
  - ANOMALY_DATA — only anomaly readings
"""

import json
import os

from fabric_client import get_fabric_client, FabricClientError

USE_FILE_FALLBACK = os.getenv("USE_FILE_FALLBACK", "false").lower() == "true"
LOG_FILE = "blockchain_logs.jsonl"


class BlockchainQuery:
    def __init__(self):
        self.fabric_client = get_fabric_client()
        if not self.fabric_client and not USE_FILE_FALLBACK:
            print("Warning: Fabric not available. Queries will return empty unless USE_FILE_FALLBACK=true.")

    def query_all_anomalies(self):
        """Query ANOMALY_DATA collection from CouchDB via chaincode."""
        if self.fabric_client:
            try:
                return self.fabric_client.get_all_anomalies()
            except FabricClientError as e:
                print(f"Error querying ANOMALY_DATA: {e}")
                if USE_FILE_FALLBACK:
                    return self._query_file_anomalies()
                return []
        return self._query_file_anomalies() if USE_FILE_FALLBACK else []

    def query_all_logs(self):
        """Query ALL_DATA collection from CouchDB via chaincode."""
        if self.fabric_client:
            try:
                return self.fabric_client.get_all_logs()
            except FabricClientError as e:
                print(f"Error querying ALL_DATA: {e}")
                if USE_FILE_FALLBACK:
                    return self._query_file_logs()
                return []
        return self._query_file_logs() if USE_FILE_FALLBACK else []

    def query_by_sensor(self, sensor_id):
        if self.fabric_client:
            try:
                return self.fabric_client.get_logs_by_sensor(sensor_id)
            except FabricClientError as e:
                print(f"Error querying by sensor: {e}")
                if USE_FILE_FALLBACK:
                    return self._query_file_by_sensor(sensor_id)
                return []
        return self._query_file_by_sensor(sensor_id) if USE_FILE_FALLBACK else []

    def get_anomaly_count(self):
        if self.fabric_client:
            try:
                return self.fabric_client.get_anomaly_count()
            except FabricClientError as e:
                print(f"Error querying anomaly count: {e}")
                if USE_FILE_FALLBACK:
                    return len(self._query_file_anomalies())
                return 0
        return len(self._query_file_anomalies()) if USE_FILE_FALLBACK else 0

    def _query_file_anomalies(self):
        anomalies = []
        if os.path.exists(LOG_FILE):
            with open(LOG_FILE, "r") as f:
                for line in f:
                    if line.strip():
                        entry = json.loads(line)
                        if entry.get("is_anomaly", False):
                            anomalies.append(entry)
        return anomalies

    def _query_file_logs(self):
        logs = []
        if os.path.exists(LOG_FILE):
            with open(LOG_FILE, "r") as f:
                for line in f:
                    if line.strip():
                        logs.append(json.loads(line))
        return logs

    def _query_file_by_sensor(self, sensor_id):
        return [e for e in self._query_file_logs() if e.get("sensor_id") == sensor_id]


def print_results(data, title="Results"):
    print(f"\n{'='*60}")
    print(f"{title}")
    print(f"{'='*60}")

    if not data:
        print("No data found.")
        return

    print(f"Total entries: {len(data)}\n")

    for entry in data:
        anomaly_marker = "⚠️  ANOMALY" if entry.get("is_anomaly", False) else "✓ Normal"
        print(f"{anomaly_marker}")
        print(f"  Sensor ID: {entry.get('sensor_id', 'N/A')}")
        print(f"  Timestamp: {entry.get('timestamp', 'N/A')}")
        print(f"  Temperature: {entry.get('temperature', 0):.2f}°C")
        print(f"  Humidity: {entry.get('humidity', 0):.2f}%")
        print(f"  Pressure: {entry.get('pressure', 0):.2f} hPa")
        if entry.get("is_anomaly", False):
            print(f"  Anomaly Score: {entry.get('anomaly_score', 0):.4f}")
        print()


def main():
    query = BlockchainQuery()

    while True:
        print("\n" + "=" * 60)
        print("Blockchain Query Interface (CouchDB)")
        print("=" * 60)
        print("1. Get all anomalies (ANOMALY_DATA table)")
        print("2. Get all logs (ALL_DATA table)")
        print("3. Get logs by sensor ID")
        print("4. Get anomaly count")
        print("5. Exit")
        print("=" * 60)

        choice = input("Enter your choice (1-5): ").strip()

        if choice == "1":
            print_results(query.query_all_anomalies(), "ANOMALY_DATA — All Anomalies")
        elif choice == "2":
            print_results(query.query_all_logs(), "ALL_DATA — All Logs")
        elif choice == "3":
            sensor_id = input("Enter sensor ID: ").strip()
            print_results(query.query_by_sensor(sensor_id), f"ALL_DATA — Sensor: {sensor_id}")
        elif choice == "4":
            count = query.get_anomaly_count()
            print(f"\nTotal anomalies in ANOMALY_DATA: {count}")
        elif choice == "5":
            print("Exiting...")
            break
        else:
            print("Invalid choice. Please try again.")


if __name__ == "__main__":
    main()
