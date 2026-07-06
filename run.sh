#!/usr/bin/env bash
# Helper to run Python components with blockchain environment loaded
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"

if [ -f "${PROJECT_DIR}/blockchain/.env" ]; then
    # shellcheck source=/dev/null
    source "${PROJECT_DIR}/blockchain/.env"
fi

cd "${PROJECT_DIR}"

case "${1:-help}" in
    subscriber)  python3 subscriber.py ;;
    publisher)   python3 publisher.py ;;
    dashboard)   python3 dashboard.py ;;
    query)       python3 query.py ;;
    train)       python3 train_model.py ;;
    mqtt)        docker compose up -d mosquitto ;;
    setup)       bash blockchain/setup.sh ;;
    teardown)    bash blockchain/teardown.sh ;;
    *)
        echo "Usage: ./run.sh [command]"
        echo ""
        echo "Commands:"
        echo "  setup       Start Fabric + CouchDB + deploy chaincode"
        echo "  teardown    Stop Fabric network"
        echo "  mqtt        Start MQTT broker (Docker)"
        echo "  train       Train anomaly detection model"
        echo "  subscriber  Start MQTT subscriber + blockchain logger"
        echo "  publisher   Start sensor data publisher"
        echo "  dashboard   Start web dashboard"
        echo "  query       Interactive blockchain query CLI"
        ;;
esac
