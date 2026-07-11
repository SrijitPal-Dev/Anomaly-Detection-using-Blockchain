#!/usr/bin/env python3
"""
Shared Hyperledger Fabric client for invoking and querying chaincode.

Uses the Fabric peer CLI (installed via fabric-samples setup) for reliable
interaction with the test-network and CouchDB-backed world state.
"""

import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any, List, Optional

try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = None

_PROJECT_ROOT = Path(__file__).resolve().parent
_BLOCKCHAIN_ENV = _PROJECT_ROOT / "blockchain" / ".env"


def _load_blockchain_env() -> None:
    """Load blockchain/.env (bash 'export' syntax is not parsed by python-dotenv)."""
    if not _BLOCKCHAIN_ENV.exists():
        return
    for line in _BLOCKCHAIN_ENV.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line.removeprefix("export ")
        if "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_blockchain_env()


class FabricClientError(Exception):
    """Raised when Fabric peer commands fail."""


class FabricClient:
    """Client for Hyperledger Fabric chaincode invoke/query via peer CLI."""

    def __init__(self):
        self.channel = os.getenv("BLOCKCHAIN_CHANNEL", "mychannel")
        self.chaincode = os.getenv("BLOCKCHAIN_CHAINCODE", "anomaly-detection")
        self.peer_address = os.getenv("FABRIC_PEER_ADDRESS", "localhost:7051")
        self.peer2_address = os.getenv("FABRIC_PEER2_ADDRESS", "localhost:9051")
        self.orderer_address = os.getenv("FABRIC_ORDERER_ADDRESS", "localhost:7050")
        self.msp_id = os.getenv("FABRIC_MSP_ID", "Org1MSP")
        self.crypto_path = os.getenv(
            "FABRIC_CRYPTO_PATH",
            os.path.join(os.path.dirname(__file__), "blockchain", "organizations"),
        )
        self.peer_binary = self._resolve_peer_binary(os.getenv("FABRIC_PEER_BINARY", "peer"))
        self._available = self._check_availability()

    @property
    def is_available(self) -> bool:
        return self._available

    def _resolve_peer_binary(self, configured_binary: str) -> str:
        if os.path.isabs(configured_binary) and os.path.exists(configured_binary):
            return configured_binary
        resolved = shutil.which(configured_binary)
        if resolved:
            return resolved
        fallback = os.path.expanduser("~/fabric-samples/bin/peer")
        if os.path.exists(fallback):
            return fallback
        return configured_binary

    def _check_availability(self) -> bool:
        if not self.peer_binary or not (
            os.path.isabs(self.peer_binary) and os.path.exists(self.peer_binary)
        ) and not shutil.which(self.peer_binary):
            return False
        peer_tls = os.path.join(
            self.crypto_path,
            "peerOrganizations/org1.example.com/peers/peer0.org1.example.com/tls/ca.crt",
        )
        admin_msp = os.path.join(
            self.crypto_path,
            "peerOrganizations/org1.example.com/users/Admin@org1.example.com/msp",
        )
        orderer_tls = os.path.join(
            self.crypto_path,
            "ordererOrganizations/example.com/orderers/orderer.example.com/msp/tlscacerts/tlsca.example.com-cert.pem",
        )
        return all(os.path.exists(p) for p in (peer_tls, admin_msp, orderer_tls))

    def _peer_env(self) -> dict:
        env = os.environ.copy()
        env["CORE_PEER_TLS_ENABLED"] = "true"
        env["CORE_PEER_LOCALMSPID"] = self.msp_id
        env["CORE_PEER_TLS_ROOTCERT_FILE"] = os.path.join(
            self.crypto_path,
            "peerOrganizations/org1.example.com/peers/peer0.org1.example.com/tls/ca.crt",
        )
        env["CORE_PEER_MSPCONFIGPATH"] = os.path.join(
            self.crypto_path,
            "peerOrganizations/org1.example.com/users/Admin@org1.example.com/msp",
        )
        env["CORE_PEER_ADDRESS"] = self.peer_address
        env["FABRIC_CFG_PATH"] = os.getenv(
            "FABRIC_CFG_PATH",
            os.path.expanduser("~/fabric-samples/config"),
        )
        return env

    def _orderer_tls_ca(self) -> str:
        return os.path.join(
            self.crypto_path,
            "ordererOrganizations/example.com/orderers/orderer.example.com/msp/tlscacerts/tlsca.example.com-cert.pem",
        )

    def _peer_tls_ca(self) -> str:
        return os.path.join(
            self.crypto_path,
            "peerOrganizations/org1.example.com/peers/peer0.org1.example.com/tls/ca.crt",
        )

    def _peer2_tls_ca(self) -> str:
        return os.path.join(
            self.crypto_path,
            "peerOrganizations/org2.example.com/peers/peer0.org2.example.com/tls/ca.crt",
        )

    def invoke(self, function: str, *args: str) -> bool:
        """Submit a chaincode transaction (write to blockchain / CouchDB)."""
        payload = json.dumps({"function": function, "Args": list(args)})
        cmd = [
            self.peer_binary,
            "chaincode",
            "invoke",
            "-o",
            self.orderer_address,
            "--ordererTLSHostnameOverride",
            "orderer.example.com",
            "--tls",
            "--cafile",
            self._orderer_tls_ca(),
            "-C",
            self.channel,
            "-n",
            self.chaincode,
            "--peerAddresses",
            self.peer_address,
            "--tlsRootCertFiles",
            self._peer_tls_ca(),
            "--peerAddresses",
            self.peer2_address,
            "--tlsRootCertFiles",
            self._peer2_tls_ca(),
            "-c",
            payload,
        ]
        result = subprocess.run(
            cmd,
            env=self._peer_env(),
            capture_output=True,
            text=True,
            check=False,
        )
        output = f"{result.stdout}\n{result.stderr}"
        if result.returncode != 0 or "status:200" not in output:
            raise FabricClientError(
                f"Invoke {function} failed: {result.stderr or result.stdout}"
            )
        return True

    def query(self, function: str, *args: str) -> Any:
        """Evaluate a chaincode query (read from CouchDB world state)."""
        payload = json.dumps({"function": function, "Args": list(args)})
        cmd = [
            self.peer_binary,
            "chaincode",
            "query",
            "-C",
            self.channel,
            "-n",
            self.chaincode,
            "-c",
            payload,
        ]
        result = subprocess.run(
            cmd,
            env=self._peer_env(),
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode != 0:
            raise FabricClientError(
                f"Query {function} failed: {result.stderr or result.stdout}"
            )

        output = result.stdout.strip()
        if not output:
            return []

        try:
            return json.loads(output)
        except json.JSONDecodeError:
            if output.isdigit():
                return int(output)
            return output

    def create_log_entry(self, log_entry: dict) -> bool:
        """Store sensor data in ALL_DATA and ANOMALY_DATA (if anomalous) tables."""
        return self.invoke("CreateLogEntry", json.dumps(log_entry))

    def get_all_logs(self) -> List[dict]:
        """Query ALL_DATA collection."""
        result = self.query("GetAllLogs")
        return result if isinstance(result, list) else []

    def get_all_anomalies(self) -> List[dict]:
        """Query ANOMALY_DATA collection."""
        result = self.query("GetAllAnomalies")
        return result if isinstance(result, list) else []

    def get_logs_by_sensor(self, sensor_id: str) -> List[dict]:
        """Query ALL_DATA filtered by sensor_id."""
        result = self.query("GetLogsBySensor", sensor_id)
        return result if isinstance(result, list) else []

    def get_anomaly_count(self) -> int:
        """Return count of records in ANOMALY_DATA."""
        result = self.query("GetAnomalyCount")
        if isinstance(result, int):
            return result
        if isinstance(result, str) and result.isdigit():
            return int(result)
        return len(self.get_all_anomalies())


def get_fabric_client() -> Optional[FabricClient]:
    """Return a connected FabricClient or None if blockchain is not configured."""
    client = FabricClient()
    if client.is_available:
        print("✓ Hyperledger Fabric client ready (CouchDB-backed world state)")
        return client
    print("Warning: Fabric peer/crypto not found. Run: ./blockchain/setup.sh")
    return None
