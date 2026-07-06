# Complete Setup Guide — Anomaly Detection with Blockchain (CouchDB)

This guide walks you through running the entire project on **Docker Desktop**, setting up the **Hyperledger Fabric** network with **CouchDB**, and running all components.

---

## Architecture

```
publisher.py ──► MQTT (Mosquitto) ──► subscriber.py ──► Fabric Chaincode
                                                              │
                                         ┌────────────────────┴────────────────────┐
                                         ▼                                         ▼
                                   ALL_DATA table                          ANOMALY_DATA table
                              (every sensor reading)                    (anomalies only)
                                         │                                         │
                                         └──────────► CouchDB (peer world state) ◄─┘
                                                              │
                                         query.py / dashboard.py (read via chaincode)
```

| Collection | CouchDB composite key prefix | Contents |
|------------|------------------------------|----------|
| **ALL_DATA** | `ALL_DATA~timestamp~sensor_id` | Every sensor reading (normal + anomalous) |
| **ANOMALY_DATA** | `ANOMALY_DATA~timestamp~sensor_id` | Only readings flagged as anomalies |

---

## Prerequisites

Install these before starting:

| Tool | Version | Purpose |
|------|---------|---------|
| **Docker Desktop** | Latest | MQTT broker + Fabric network containers |
| **Python** | 3.8+ | Application scripts |
| **Git** | Any | Clone fabric-samples |
| **Go** | 1.20+ | Build chaincode (auto-used by Fabric deploy) |
| **curl** | Any | Install Fabric binaries |

---

## Step 1 — Clone / Open the Project

```bash
cd /Users/srijitpal/Downloads/Anomaly-Detection--System-main
```

---

## Step 2 — Python Virtual Environment

```bash
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

---

## Step 3 — Start Docker Desktop

1. Open **Docker Desktop** and wait until it shows **Running**.
2. Verify Docker works:

```bash
docker info
```

---

## Step 4 — Start MQTT Broker (Docker)

```bash
docker compose up -d mosquitto
```

Verify:

```bash
docker ps | grep mqtt-broker
# Should show port 1883 mapped
```

---

## Step 5 — Set Up Hyperledger Fabric + CouchDB + Deploy Chaincode

This script will:
- Clone `fabric-samples` (if missing)
- Install Fabric binaries (`peer`, etc.)
- Start the test-network with **CouchDB** as the state database
- Deploy the `anomaly-detection` chaincode
- Copy crypto material to `blockchain/organizations/`

```bash
chmod +x blockchain/setup.sh blockchain/teardown.sh run.sh
./blockchain/setup.sh
```

**Expected time:** 5–15 minutes on first run (downloads Fabric images).

After success, load the environment:

```bash
source blockchain/.env
```

Verify Fabric peer is reachable:

```bash
peer version
peer chaincode query -C mychannel -n anomaly-detection -c '{"function":"GetAllLogs","Args":[]}'
# Should return: []
```

### View CouchDB directly

| Org | URL | Credentials |
|-----|-----|-------------|
| Org1 | http://localhost:5984 | admin / adminpw |
| Org2 | http://localhost:7984 | admin / adminpw |

After data flows, inspect the ledger database:

```bash
curl -s -u admin:adminpw "http://localhost:5984/mychannel/_all_docs?include_docs=true" | python3 -m json.tool
```

You will see documents with composite keys like `ALL_DATA~...` and `ANOMALY_DATA~...`.

---

## Step 6 — Train the Anomaly Detection Model (One-Time)

```bash
source venv/bin/activate
source blockchain/.env
python3 train_model.py
```

Creates `anomaly_detector_model.joblib`.

---

## Step 7 — Run the Application (4 Terminals)

Open **4 separate terminals**. In each one:

```bash
cd /Users/srijitpal/Downloads/Anomaly-Detection--System-main
source venv/bin/activate
source blockchain/.env
```

### Terminal 1 — Subscriber (MQTT + Blockchain Logger)

```bash
python3 subscriber.py
```

Expected output:
```
✓ Hyperledger Fabric client ready (CouchDB-backed world state)
✓ Pretrained model loaded successfully!
Successfully connected to MQTT broker
```

### Terminal 2 — Publisher (Sensor Data Generator)

```bash
python3 publisher.py
```

Expected output:
```
Published data: SENSOR_3 at 2026-...
```

### Terminal 3 — Dashboard (Optional)

```bash
python3 dashboard.py
```

Open: **http://localhost:5001**

### Terminal 4 — Query CLI (Optional)

```bash
python3 query.py
```

Menu options:
1. Get all anomalies (**ANOMALY_DATA** table)
2. Get all logs (**ALL_DATA** table)
3. Get logs by sensor ID
4. Get anomaly count

---

## Quick Run Script (Alternative)

After initial setup, use the helper script:

```bash
./run.sh mqtt         # Start MQTT
./run.sh subscriber   # Terminal 1
./run.sh publisher    # Terminal 2
./run.sh dashboard    # Terminal 3
./run.sh query        # Terminal 4
```

---

## Environment Variables

Copy and customize:

```bash
cp .env.example .env
```

| Variable | Default | Description |
|----------|---------|-------------|
| `MQTT_BROKER` | `localhost` | MQTT broker host |
| `MQTT_PORT` | `1883` | MQTT broker port |
| `BLOCKCHAIN_CHANNEL` | `mychannel` | Fabric channel |
| `BLOCKCHAIN_CHAINCODE` | `anomaly-detection` | Chaincode name |
| `FABRIC_CRYPTO_PATH` | `blockchain/organizations` | Crypto material path |
| `USE_FILE_FALLBACK` | `false` | Set `true` to log to file instead of blockchain |

---

## Stopping Everything

```bash
# Stop Python apps: Ctrl+C in each terminal

# Stop MQTT
docker compose down

# Stop Fabric network
./blockchain/teardown.sh
# or: ./run.sh teardown
```

---

## Troubleshooting

### Docker not running
```
Cannot connect to the Docker daemon
```
→ Start Docker Desktop and wait until fully running.

### Fabric peer not found
```
Warning: Fabric peer/crypto not found
```
→ Run `./blockchain/setup.sh` and `source blockchain/.env`.

### MQTT connection refused
→ Ensure Mosquitto is running: `docker compose up -d mosquitto`

### Chaincode invoke fails
→ Check network is up: `docker ps | grep peer`
→ Re-deploy: `./blockchain/setup.sh`

### Empty CouchDB
→ Ensure subscriber is running and shows `✓ Logged to blockchain`
→ Wait a few seconds after publisher sends data (Fabric block commit)

### Encryption key mismatch
→ Delete `encryption_key.key` and restart both publisher and subscriber so they share a new key.

---

## File Structure (Updated)

```
.
├── chaincode/                    # Go chaincode (ALL_DATA + ANOMALY_DATA)
│   ├── chaincode.go
│   ├── go.mod
│   └── META-INF/statedb/couchdb/indexes/
├── blockchain/
│   ├── setup.sh                  # Start Fabric + CouchDB + deploy
│   ├── teardown.sh               # Stop Fabric network
│   ├── .env                      # Auto-generated env (after setup)
│   └── organizations/            # Crypto material (after setup)
├── fabric_client.py              # Shared Fabric peer CLI client
├── publisher.py                  # Sensor data generator
├── subscriber.py                 # MQTT + ML + blockchain logger
├── query.py                      # Query ALL_DATA / ANOMALY_DATA
├── dashboard.py                  # Web dashboard
├── docker-compose.yml            # MQTT broker
├── run.sh                        # Helper script
└── SETUP.md                      # This file
```

---

## Chaincode Functions

| Function | Table | Description |
|----------|-------|-------------|
| `CreateLogEntry` | ALL_DATA + ANOMALY_DATA | Store reading; duplicate to ANOMALY_DATA if anomalous |
| `GetAllLogs` | ALL_DATA | Query all sensor readings |
| `GetAllAnomalies` | ANOMALY_DATA | Query anomaly readings only |
| `GetLogsBySensor` | ALL_DATA | Filter by sensor ID |
| `GetAnomalyCount` | ANOMALY_DATA | Count anomalies |
