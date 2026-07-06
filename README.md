# Anomaly Detection System with Blockchain Logging

A comprehensive system that generates synthetic sensor data, encrypts it, publishes to MQTT, detects anomalies using machine learning, and logs everything to a Hyperledger Fabric blockchain.

## Architecture

```
Publisher → MQTT Broker → Subscriber → Anomaly Detection → Blockchain
                                                              ↓
                                                         Query & Dashboard
```

## Components

1. **Publisher (`publisher.py`)**: Generates synthetic sensor data, encrypts it, and publishes to MQTT
2. **Subscriber (`subscriber.py`)**: Receives encrypted data, decrypts it, detects anomalies using Isolation Forest, and logs to blockchain
3. **Blockchain Chaincode (`chaincode.go`)**: Hyperledger Fabric smart contract for immutable logging
4. **Query (`query.py`)**: Command-line interface to query anomalies and logs from blockchain
5. **Dashboard (`dashboard.py`)**: Web-based visualization of sensor data and anomalies

## Prerequisites

- Python 3.8+
- MQTT Broker (Mosquitto recommended)
- Hyperledger Fabric network (or use file-based fallback)
- Go 1.18+ (for chaincode compilation)

## Installation

1. **Clone or download this repository**

2. **Create a virtual environment (recommended):**
   ```bash
   python3 -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install Python dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Train and save pretrained model (recommended for immediate anomaly detection):**
   ```bash
   python3 train_model.py
   ```
   This creates `anomaly_detector_model.joblib` which will be automatically loaded by the subscriber.
   **Note:** Without this, the subscriber will train the model on-the-fly after collecting 10 samples.

3. **Set up MQTT Broker:**
   
   **Easiest way (auto-detects Docker or local):**
   ```bash
   ./start_mqtt.sh
   ```
   
   **Using Docker:**
   ```bash
   docker-compose up -d mosquitto
   ```
   
   **Using Local Mosquitto:**
   ```bash
   # macOS
   brew install mosquitto  # if not installed
   mosquitto -c mosquitto.conf -d
   
   # Linux
   sudo apt-get install mosquitto mosquitto-clients
   sudo systemctl start mosquitto
   ```

4. **Set up Hyperledger Fabric (Optional):**
   
   If you have a Hyperledger Fabric network running, create a `network.json` file with your network configuration. Otherwise, the system will automatically fall back to file-based logging (`blockchain_logs.jsonl`).

   Example `network.json` structure:
   ```json
   {
     "organizations": {
       "org1.example.com": {
         "mspid": "Org1MSP",
         "peers": ["peer0.org1.example.com"],
         "certificateAuthorities": ["ca.org1.example.com"]
       }
     },
     "orderers": {
       "orderer.example.com": {
         "url": "grpc://localhost:7050"
       }
     },
     "channels": {
       "mychannel": {
         "orderers": ["orderer.example.com"],
         "peers": {
           "peer0.org1.example.com": {}
         }
       }
     }
   }
   ```

## Usage

**Quick Start (using helper script):**
```bash
./run.sh subscriber   # Start subscriber
./run.sh publisher    # Start publisher (in another terminal)
./run.sh dashboard    # Start dashboard
./run.sh query        # Query blockchain
```

**Manual Start:**

### 1. Activate the virtual environment (if using one)

```bash
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

### 2. Start the Subscriber (in one terminal)

```bash
python3 subscriber.py
```

The subscriber will:
- Connect to MQTT broker
- Receive and decrypt data
- Detect anomalies using Isolation Forest
- Log to blockchain (or file if blockchain unavailable)

### 3. Start the Publisher (in another terminal)

```bash
# Make sure virtual environment is activated
source venv/bin/activate  # On Windows: venv\Scripts\activate
python3 publisher.py
```

The publisher will:
- Generate synthetic sensor data
- Encrypt the data
- Publish to MQTT topic `sensor/data`
- Run for 60 seconds by default

**Customize publisher:**
```python
# Edit publisher.py to change:
publisher.run(interval=5, duration=60)  # interval in seconds, duration=None for infinite
```

### 4. Query the Blockchain

```bash
# Make sure virtual environment is activated
source venv/bin/activate  # On Windows: venv\Scripts\activate
python3 query.py
```

Interactive menu options:
1. Get all anomalies
2. Get all logs (normal + anomalous)
3. Get logs by sensor ID
4. Get anomaly count
5. Exit

### 5. View the Dashboard

```bash
# Make sure virtual environment is activated
source venv/bin/activate  # On Windows: venv\Scripts\activate
python3 dashboard.py
```

Then open your browser to: `http://localhost:5001` (or port 5000 if available)

The dashboard shows:
- Real-time statistics
- Temperature, humidity, and pressure charts
- Anomaly distribution
- Recent logs table with anomaly highlighting

## Configuration

Set environment variables to customize behavior:

```bash
export MQTT_BROKER="localhost"
export MQTT_PORT="1883"
export MQTT_TOPIC="sensor/data"
export BLOCKCHAIN_CHANNEL="mychannel"
export BLOCKCHAIN_CHAINCODE="anomaly-detection"
```

Or create a `.env` file:
```
MQTT_BROKER=localhost
MQTT_PORT=1883
MQTT_TOPIC=sensor/data
BLOCKCHAIN_CHANNEL=mychannel
BLOCKCHAIN_CHAINCODE=anomaly-detection
```

## Data Flow

1. **Data Generation**: Publisher generates synthetic sensor readings (temperature, humidity, pressure) with occasional anomalies (5% chance)

2. **Encryption**: Data is encrypted using Fernet symmetric encryption before transmission

3. **MQTT Publishing**: Encrypted data is published to MQTT broker

4. **MQTT Subscription**: Subscriber receives encrypted messages

5. **Decryption**: Data is decrypted using the shared encryption key

6. **Anomaly Detection**: Isolation Forest ML model detects anomalies in the sensor data

7. **Blockchain Logging**: All data (normal and anomalous) is logged to Hyperledger Fabric blockchain for immutability and auditability

8. **Query & Visualization**: Query script and dashboard retrieve and display data from blockchain

## Anomaly Detection

The system uses **Isolation Forest** algorithm from scikit-learn with a **pretrained model**:
- **Pretrained Model**: Loads `anomaly_detector_model.joblib` on startup (if available)
- **Fallback**: If no pretrained model exists, trains on-the-fly after 10 samples
- **Fixed Threshold**: Uses fixed threshold (-0.15) for anomaly detection
- **Detection Rule**: `score < -0.15` = anomaly

**To create/update the pretrained model:**
```bash
python3 train_model.py
```

This generates a model trained on 1000 synthetic normal sensor readings, allowing immediate anomaly detection without waiting for training data.

## Blockchain Features

The Hyperledger Fabric chaincode provides:
- `createLogEntry`: Log sensor data and anomaly status
- `getAllAnomalies`: Retrieve all detected anomalies
- `getAllLogs`: Retrieve all logs (normal + anomalous)
- `getLogsBySensor`: Get logs for a specific sensor
- `getAnomalyCount`: Get total count of anomalies

## File Structure

```
.
├── publisher.py          # Data generation and MQTT publishing
├── subscriber.py         # MQTT subscription and anomaly detection
├── query.py             # Blockchain query interface
├── dashboard.py         # Web dashboard server
├── chaincode.go         # Hyperledger Fabric chaincode
├── templates/
│   └── dashboard.html   # Dashboard frontend
├── requirements.txt     # Python dependencies
├── README.md           # This file
├── encryption_key.key   # Auto-generated encryption key
└── blockchain_logs.jsonl  # Fallback log file (if blockchain unavailable)
```

## Troubleshooting

### MQTT Connection Issues
- Ensure MQTT broker is running: `mosquitto -v`
- Check broker address and port in environment variables
- Test connection: `mosquitto_sub -h localhost -t sensor/data`

### Blockchain Connection Issues
- If blockchain is unavailable, system automatically falls back to file-based logging
- Check `network.json` configuration
- Ensure Hyperledger Fabric network is running and accessible

### Encryption Key Issues
- The encryption key is auto-generated on first run
- Both publisher and subscriber must use the same key file
- Key file: `encryption_key.key` (auto-created)

## Security Notes

- Encryption key is stored locally - ensure proper file permissions
- For production, use secure key management
- MQTT broker should be secured with authentication
- Blockchain network should be properly configured with TLS

## License

This project is provided as-is for educational and research purposes.

## Future Enhancements

- Real-time anomaly alerts/notifications
- Multiple sensor types support
- Advanced ML models (LSTM, Autoencoders)
- Blockchain-based anomaly consensus
- Mobile app for monitoring
- Historical data analysis and trends

