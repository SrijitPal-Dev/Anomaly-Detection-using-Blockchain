# Quick Run Guide

See **[SETUP.md](SETUP.md)** for the full Docker + Fabric + CouchDB setup.

## Quick Start (after `./blockchain/setup.sh`)

```bash
# Terminal setup (each terminal)
source venv/bin/activate
source blockchain/.env

# 1. MQTT broker
docker compose up -d mosquitto

# 2. Train model (one-time)
python3 train_model.py

# 3. Start components (separate terminals)
python3 subscriber.py    # Terminal 1
python3 publisher.py     # Terminal 2
python3 dashboard.py       # Terminal 3 → http://localhost:5001
python3 query.py           # Terminal 4 (optional)
```

Or use the helper script:

```bash
./run.sh setup       # First-time blockchain setup
./run.sh mqtt        # Start MQTT
./run.sh subscriber  # Start subscriber
./run.sh publisher   # Start publisher
./run.sh dashboard   # Start dashboard
```

## Data Storage

| Table | Description |
|-------|-------------|
| **ALL_DATA** | Every sensor reading stored on blockchain/CouchDB |
| **ANOMALY_DATA** | Only anomaly readings stored on blockchain/CouchDB |

CouchDB UI: http://localhost:5984 (admin / adminpw)
