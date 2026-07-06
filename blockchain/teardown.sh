#!/usr/bin/env bash
# Tear down the Fabric test-network started by setup.sh
set -euo pipefail

FABRIC_SAMPLES_DIR="${FABRIC_SAMPLES_DIR:-${HOME}/fabric-samples}"
TEST_NETWORK="${FABRIC_SAMPLES_DIR}/test-network"

if [ -d "${TEST_NETWORK}" ]; then
    echo ">> Stopping Fabric test-network..."
    cd "${TEST_NETWORK}"
    ./network.sh down
    echo "✓ Network stopped."
else
    echo "No fabric-samples test-network found at ${TEST_NETWORK}"
fi
