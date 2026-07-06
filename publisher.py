#!/usr/bin/env python3
"""
Publisher: Generates synthetic data, encrypts it, and publishes to MQTT broker.
"""

import json
import time
import random
import os
from datetime import datetime
from cryptography.fernet import Fernet
import paho.mqtt.client as mqtt

# Configuration (use environment variables for Docker/local setup)
MQTT_BROKER = os.getenv("MQTT_BROKER", "localhost")
MQTT_PORT = int(os.getenv("MQTT_PORT", 1883))
MQTT_TOPIC = os.getenv("MQTT_TOPIC", "sensor/data")
ENCRYPTION_KEY_FILE = "encryption_key.key"


class DataPublisher:
    def __init__(self):
        self.client = None
        self.cipher = None
        self.setup_encryption()
        self.setup_mqtt()

    # ---------- ENCRYPTION SETUP ----------

    def setup_encryption(self):
        """Setup encryption key and cipher."""
        if os.path.exists(ENCRYPTION_KEY_FILE):
            with open(ENCRYPTION_KEY_FILE, "rb") as f:
                key = f.read()
            print("Loaded existing encryption key")
        else:
            key = Fernet.generate_key()
            with open(ENCRYPTION_KEY_FILE, "wb") as f:
                f.write(key)
            print(f"Generated new encryption key: {ENCRYPTION_KEY_FILE}")

        self.cipher = Fernet(key)
        print("Encryption setup complete")

    # ---------- MQTT SETUP ----------

    def setup_mqtt(self):
        """Setup MQTT client connection."""
        # Use newer callback API to remove deprecation warning
        # (If this causes issues, you can go back to: mqtt.Client())
        self.client = mqtt.Client(
            mqtt.CallbackAPIVersion.VERSION2,
        )

        self.client.on_connect = self.on_connect
        self.client.on_publish = self.on_publish

        # Try to connect once (you can add retry if you want)
        print(f"Connecting to MQTT broker at {MQTT_BROKER}:{MQTT_PORT} ...")
        try:
            # This is the line that fails if broker refuses:
            self.client.connect(MQTT_BROKER, MQTT_PORT, keepalive=60)
            self.client.loop_start()
            print("MQTT connect() call completed, waiting for on_connect callback...")
        except Exception as e:
            print(f"Error connecting to MQTT broker at {MQTT_BROKER}:{MQTT_PORT}: {e}")
            # Re-raise so that you see the traceback (as you do now)
            raise

    # ---------- MQTT CALLBACKS ----------

    # For Callback API v2, on_connect signature is:
    # on_connect(client, userdata, flags, reasonCode, properties)
    def on_connect(self, client, userdata, flags, reason_code, properties=None):
        """Callback for when client connects to broker."""
        if isinstance(reason_code, mqtt.ReasonCode):
            success = not reason_code.is_failure
        else:
            success = reason_code == mqtt.MQTT_ERR_SUCCESS

        if success:
            print("Successfully connected to MQTT broker")
        else:
            print(f"Failed to connect, reason_code={reason_code}")

    def on_publish(self, client, userdata, mid, properties=None, reason_codes=None):
        """Callback for when message is published."""
        # You can add logging here if you want
        pass

    # ---------- DATA GENERATION ----------

    def generate_synthetic_data(self):
        """Generate synthetic sensor data with occasional anomalies."""
        base_temp = 25.0
        base_humidity = 50.0
        base_pressure = 1013.25

        # Inject anomalies (20% chance)
        is_anomaly = random.random() < 0.20

        if is_anomaly:
            anomaly_type = random.choice(
                [
                    "high_temp",
                    "low_temp",
                    "high_humidity",
                    "low_humidity",
                    "high_pressure",
                    "low_pressure",
                    "multi",
                ]
            )

            if anomaly_type == "high_temp":
                temperature = base_temp + random.uniform(15, 35)
                humidity = base_humidity + random.uniform(-5, 5)
                pressure = base_pressure + random.uniform(-5, 5)
            elif anomaly_type == "low_temp":
                temperature = base_temp + random.uniform(-20, -10)
                humidity = base_humidity + random.uniform(-5, 5)
                pressure = base_pressure + random.uniform(-5, 5)
            elif anomaly_type == "high_humidity":
                temperature = base_temp + random.uniform(-2, 2)
                humidity = base_humidity + random.uniform(30, 50)
                pressure = base_pressure + random.uniform(-5, 5)
            elif anomaly_type == "low_humidity":
                temperature = base_temp + random.uniform(-2, 2)
                humidity = base_humidity + random.uniform(-40, -20)
                pressure = base_pressure + random.uniform(-5, 5)
            elif anomaly_type == "high_pressure":
                temperature = base_temp + random.uniform(-2, 2)
                humidity = base_humidity + random.uniform(-5, 5)
                pressure = base_pressure + random.uniform(50, 150)
            elif anomaly_type == "low_pressure":
                temperature = base_temp + random.uniform(-2, 2)
                humidity = base_humidity + random.uniform(-5, 5)
                pressure = base_pressure + random.uniform(-150, -50)
            else:  # multi
                temperature = base_temp + random.uniform(-15, 25)
                humidity = base_humidity + random.uniform(-30, 40)
                pressure = base_pressure + random.uniform(-100, 100)
        else:
            temperature = base_temp + random.uniform(-2, 2)
            humidity = base_humidity + random.uniform(-5, 5)
            pressure = base_pressure + random.uniform(-5, 5)

        data = {
            "timestamp": datetime.now().isoformat(),
            "sensor_id": f"SENSOR_{random.randint(1, 10)}",
            "temperature": round(temperature, 2),
            "humidity": round(humidity, 2),
            "pressure": round(pressure, 2),
            "is_anomaly": is_anomaly,
        }
        return data

    # ---------- ENCRYPT + PUBLISH ----------

    def encrypt_data(self, data):
        """Encrypt data using Fernet symmetric encryption."""
        json_data = json.dumps(data).encode("utf-8")
        encrypted_data = self.cipher.encrypt(json_data)
        return encrypted_data

    def publish_data(self, data):
        """Encrypt and publish data to MQTT topic."""
        try:
            encrypted_data = self.encrypt_data(data)
            result = self.client.publish(MQTT_TOPIC, encrypted_data, qos=1)

            if result.rc == mqtt.MQTT_ERR_SUCCESS:
                print(f"Published data: {data['sensor_id']} at {data['timestamp']}")
                return True
            else:
                print(f"Failed to publish data: result.rc={result.rc}")
                return False
        except Exception as e:
            print(f"Error publishing data: {e}")
            return False

    # ---------- MAIN LOOP ----------

    def run(self, interval=5, duration=None):
        """Run publisher for specified duration or indefinitely."""
        print(f"Starting publisher. Publishing every {interval} seconds...")
        start_time = time.time()
        count = 0

        try:
            while True:
                data = self.generate_synthetic_data()
                self.publish_data(data)
                count += 1

                if duration and (time.time() - start_time) >= duration:
                    break

                time.sleep(interval)
        except KeyboardInterrupt:
            print("\nPublisher stopped by user")
        finally:
            self.client.loop_stop()
            self.client.disconnect()
            print(f"Total messages published: {count}")


if __name__ == "__main__":
    publisher = DataPublisher()
    publisher.run(interval=5, duration=None)  # Run indefinitely
