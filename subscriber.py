#!/usr/bin/env python3
"""
Subscriber: Receives encrypted data from MQTT, decrypts it, detects anomalies,
and logs to Hyperledger Fabric blockchain (CouchDB world state).
"""

import json
import os
from datetime import datetime
from cryptography.fernet import Fernet
import paho.mqtt.client as mqtt
import numpy as np
from sklearn.ensemble import IsolationForest
from collections import deque
try:
    import joblib
    JOBLIB_AVAILABLE = True
except ImportError:
    JOBLIB_AVAILABLE = False
    print("Warning: joblib not installed. Cannot load pretrained model. Install with: pip install joblib")

from fabric_client import get_fabric_client, FabricClientError

# Configuration
MQTT_BROKER = os.getenv("MQTT_BROKER", "localhost")
MQTT_PORT = int(os.getenv("MQTT_PORT", 1883))
MQTT_TOPIC = os.getenv("MQTT_TOPIC", "sensor/data")
ENCRYPTION_KEY_FILE = "encryption_key.key"
PRETRAINED_MODEL_FILE = "anomaly_detector_model.joblib"
USE_FILE_FALLBACK = os.getenv("USE_FILE_FALLBACK", "false").lower() == "true"

CUSTOM_ANOMALY_THRESHOLD = float(os.getenv("CUSTOM_ANOMALY_THRESHOLD", "-0.55"))
USE_CUSTOM_THRESHOLD = os.getenv("USE_CUSTOM_THRESHOLD", "true").lower() == "true"


class AnomalyDetector:
    def __init__(self, contamination=0.2):
        """Initialize Isolation Forest for anomaly detection."""
        self.model = None
        self.is_fitted = False
        self.training_data = deque(maxlen=100)

        if JOBLIB_AVAILABLE and os.path.exists(PRETRAINED_MODEL_FILE):
            try:
                print(f"Loading pretrained model from {PRETRAINED_MODEL_FILE}...")
                self.model = joblib.load(PRETRAINED_MODEL_FILE)
                self.is_fitted = True
                print("✓ Pretrained model loaded successfully!")
                print(f"  Model ready for anomaly detection (threshold: {CUSTOM_ANOMALY_THRESHOLD})")
            except Exception as e:
                print(f"Warning: Failed to load pretrained model: {e}")
                print("  Falling back to training on-the-fly...")
                self._initialize_new_model(contamination)
        else:
            if not JOBLIB_AVAILABLE:
                print("Note: joblib not available. Training model on-the-fly...")
            elif not os.path.exists(PRETRAINED_MODEL_FILE):
                print(f"Note: Pretrained model not found ({PRETRAINED_MODEL_FILE})")
                print("  Training model on-the-fly. Run 'python3 train_model.py' to create a pretrained model.")
            self._initialize_new_model(contamination)

        if not self.is_fitted:
            print(f"Anomaly detector initialized with fixed threshold: {CUSTOM_ANOMALY_THRESHOLD}")
            print(f"  (Score < {CUSTOM_ANOMALY_THRESHOLD} will be marked as anomaly)")
            print("  Model will train after collecting 10 samples")

    def _initialize_new_model(self, contamination=0.2):
        self.model = IsolationForest(contamination=contamination, random_state=42, n_estimators=100)

    def prepare_features(self, data):
        return np.array([[data['temperature'], data['humidity'], data['pressure']]])

    def detect_anomaly(self, data):
        features = self.prepare_features(data)
        self.training_data.append(data)

        if not self.is_fitted and len(self.training_data) >= 10:
            training_array = np.array([self.prepare_features(d)[0] for d in self.training_data])
            self.model.fit(training_array)
            self.is_fitted = True
            print(f"✓ Anomaly detection model trained with {len(self.training_data)} samples")
            print(f"  Model is now ready to detect anomalies (threshold: {CUSTOM_ANOMALY_THRESHOLD})")

        if self.is_fitted:
            anomaly_score = self.model.score_samples(features)
            score_value = float(anomaly_score[0])
            is_anomaly = score_value < CUSTOM_ANOMALY_THRESHOLD
            return is_anomaly, score_value

        remaining = 10 - len(self.training_data)
        if remaining > 0:
            print(f"  [Training: {len(self.training_data)}/10 samples collected, {remaining} more needed]")
        return False, 0.0


class BlockchainLogger:
    """Logs sensor data to Fabric chaincode (ALL_DATA + ANOMALY_DATA CouchDB collections)."""

    def __init__(self):
        self.fabric_client = get_fabric_client()
        if not self.fabric_client and not USE_FILE_FALLBACK:
            print("ERROR: Blockchain not available. Run ./blockchain/setup.sh first.")
            print("       Or set USE_FILE_FALLBACK=true for local file logging.")

    def log_to_blockchain(self, data, is_anomaly, anomaly_score):
        log_entry = {
            "timestamp": data.get("timestamp", datetime.now().isoformat()),
            "sensor_id": data.get("sensor_id", "UNKNOWN"),
            "temperature": data.get("temperature", 0),
            "humidity": data.get("humidity", 0),
            "pressure": data.get("pressure", 0),
            "is_anomaly": is_anomaly,
            "anomaly_score": anomaly_score,
            "detected_at": datetime.now().isoformat(),
        }

        if self.fabric_client:
            try:
                self.fabric_client.create_log_entry(log_entry)
                table = "ALL_DATA + ANOMALY_DATA" if is_anomaly else "ALL_DATA"
                print(f"✓ Logged to blockchain ({table}): {log_entry['sensor_id']} - Anomaly: {is_anomaly}")
                return True
            except FabricClientError as e:
                print(f"Error logging to blockchain: {e}")
                if USE_FILE_FALLBACK:
                    self.log_to_file(log_entry)
                return False

        if USE_FILE_FALLBACK:
            self.log_to_file(log_entry)
            return False

        print(f"✗ Skipped log (blockchain unavailable): {log_entry['sensor_id']}")
        return False

    def log_to_file(self, log_entry):
        log_file = "blockchain_logs.jsonl"
        with open(log_file, "a") as f:
            f.write(json.dumps(log_entry) + "\n")
        print(f"Logged to file fallback: {log_entry['sensor_id']} - Anomaly: {log_entry['is_anomaly']}")


class DataSubscriber:
    def __init__(self):
        self.cipher = None
        self.detector = AnomalyDetector()
        self.blockchain_logger = BlockchainLogger()
        self.setup_encryption()
        self.setup_mqtt()

    def setup_encryption(self):
        if os.path.exists(ENCRYPTION_KEY_FILE):
            with open(ENCRYPTION_KEY_FILE, "rb") as f:
                key = f.read()
            print("Loaded existing encryption key")
        else:
            key = Fernet.generate_key()
            with open(ENCRYPTION_KEY_FILE, "wb") as f:
                f.write(key)
            print(f"Generated new encryption key: {ENCRYPTION_KEY_FILE}")
            print("Note: Make sure publisher uses the same key file")

        self.cipher = Fernet(key)
        print("Decryption setup complete")

    def setup_mqtt(self):
        self.client = mqtt.Client()
        self.client.on_connect = self.on_connect
        self.client.on_message = self.on_message

        try:
            print(f"Connecting to MQTT broker at {MQTT_BROKER}:{MQTT_PORT}...")
            self.client.connect(MQTT_BROKER, MQTT_PORT, 60)
            self.client.subscribe(MQTT_TOPIC, qos=1)
            print(f"Subscribed to MQTT topic: {MQTT_TOPIC}")
        except Exception as e:
            print(f"Error connecting to MQTT broker: {e}")
            raise

    def on_connect(self, client, userdata, flags, rc):
        if rc == 0:
            print("Successfully connected to MQTT broker")
        else:
            print(f"Failed to connect, return code {rc}")

    def on_message(self, client, userdata, msg):
        try:
            decrypted_data = self.cipher.decrypt(msg.payload)
            data = json.loads(decrypted_data.decode('utf-8'))

            print(f"Received data: {data['sensor_id']} at {data['timestamp']}")
            print(f"  Temp: {data['temperature']}°C, Humidity: {data['humidity']}%, Pressure: {data['pressure']} hPa")

            is_anomaly, anomaly_score = self.detector.detect_anomaly(data)

            if is_anomaly:
                print(f"⚠️  ANOMALY DETECTED: {data['sensor_id']} - Score: {anomaly_score:.4f} (threshold: {CUSTOM_ANOMALY_THRESHOLD})")
            else:
                print(f"✓ Normal reading (Score: {anomaly_score:.4f}, threshold: {CUSTOM_ANOMALY_THRESHOLD})")

            self.blockchain_logger.log_to_blockchain(data, is_anomaly, anomaly_score)

        except Exception as e:
            print(f"Error processing message: {e}")

    def run(self):
        print("Starting subscriber...")
        try:
            self.client.loop_forever()
        except KeyboardInterrupt:
            print("\nSubscriber stopped by user")
        finally:
            self.client.loop_stop()
            self.client.disconnect()


if __name__ == "__main__":
    subscriber = DataSubscriber()
    subscriber.run()
