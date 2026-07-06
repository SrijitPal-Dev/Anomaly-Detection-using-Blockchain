package main

import (
	"encoding/json"
	"fmt"

	"github.com/hyperledger/fabric-contract-api-go/contractapi"
)

const (
	AllDataTable    = "ALL_DATA"
	AnomalyDataTable = "ANOMALY_DATA"
)

// LogEntry represents a sensor data log entry stored in CouchDB via Fabric world state.
type LogEntry struct {
	DocType      string  `json:"docType"`
	Timestamp    string  `json:"timestamp"`
	SensorID     string  `json:"sensor_id"`
	Temperature  float64 `json:"temperature"`
	Humidity     float64 `json:"humidity"`
	Pressure     float64 `json:"pressure"`
	IsAnomaly    bool    `json:"is_anomaly"`
	AnomalyScore float64 `json:"anomaly_score"`
	DetectedAt   string  `json:"detected_at"`
}

// AnomalyDetectionContract manages sensor logs in two logical CouchDB collections:
// ALL_DATA  — every sensor reading
// ANOMALY_DATA — only readings flagged as anomalies
type AnomalyDetectionContract struct {
	contractapi.Contract
}

// InitLedger creates CouchDB indexes (also defined in META-INF) and verifies the ledger is ready.
func (s *AnomalyDetectionContract) InitLedger(ctx contractapi.TransactionContextInterface) error {
	return nil
}

// CreateLogEntry stores data in ALL_DATA and, when anomalous, in ANOMALY_DATA.
func (s *AnomalyDetectionContract) CreateLogEntry(ctx contractapi.TransactionContextInterface, logEntryJSON string) error {
	var logEntry LogEntry
	if err := json.Unmarshal([]byte(logEntryJSON), &logEntry); err != nil {
		return fmt.Errorf("failed to unmarshal log entry: %v", err)
	}

	logEntry.DocType = "allData"

	allDataKey, err := ctx.GetStub().CreateCompositeKey(AllDataTable, []string{logEntry.Timestamp, logEntry.SensorID})
	if err != nil {
		return fmt.Errorf("failed to create ALL_DATA key: %v", err)
	}

	allDataBytes, err := json.Marshal(logEntry)
	if err != nil {
		return fmt.Errorf("failed to marshal log entry: %v", err)
	}

	if err := ctx.GetStub().PutState(allDataKey, allDataBytes); err != nil {
		return fmt.Errorf("failed to store in ALL_DATA: %v", err)
	}

	if logEntry.IsAnomaly {
		anomalyEntry := logEntry
		anomalyEntry.DocType = "anomalyData"

		anomalyKey, err := ctx.GetStub().CreateCompositeKey(AnomalyDataTable, []string{logEntry.Timestamp, logEntry.SensorID})
		if err != nil {
			return fmt.Errorf("failed to create ANOMALY_DATA key: %v", err)
		}

		anomalyBytes, err := json.Marshal(anomalyEntry)
		if err != nil {
			return fmt.Errorf("failed to marshal anomaly entry: %v", err)
		}

		if err := ctx.GetStub().PutState(anomalyKey, anomalyBytes); err != nil {
			return fmt.Errorf("failed to store in ANOMALY_DATA: %v", err)
		}
	}

	return nil
}

// GetLogEntry retrieves a single entry from the ALL_DATA collection.
func (s *AnomalyDetectionContract) GetLogEntry(ctx contractapi.TransactionContextInterface, timestamp string, sensorID string) (*LogEntry, error) {
	compositeKey, err := ctx.GetStub().CreateCompositeKey(AllDataTable, []string{timestamp, sensorID})
	if err != nil {
		return nil, fmt.Errorf("failed to create composite key: %v", err)
	}

	logEntryBytes, err := ctx.GetStub().GetState(compositeKey)
	if err != nil {
		return nil, fmt.Errorf("failed to read log entry: %v", err)
	}
	if logEntryBytes == nil {
		return nil, fmt.Errorf("log entry does not exist")
	}

	var logEntry LogEntry
	if err := json.Unmarshal(logEntryBytes, &logEntry); err != nil {
		return nil, fmt.Errorf("failed to unmarshal log entry: %v", err)
	}

	return &logEntry, nil
}

// GetAllLogs returns every entry from the ALL_DATA collection (CouchDB rich query).
func (s *AnomalyDetectionContract) GetAllLogs(ctx contractapi.TransactionContextInterface) ([]*LogEntry, error) {
	query := `{"selector":{"docType":"allData"}}`
	return s.queryLogs(ctx, query)
}

// GetAllAnomalies returns every entry from the ANOMALY_DATA collection (CouchDB rich query).
func (s *AnomalyDetectionContract) GetAllAnomalies(ctx contractapi.TransactionContextInterface) ([]*LogEntry, error) {
	query := `{"selector":{"docType":"anomalyData"}}`
	return s.queryLogs(ctx, query)
}

// GetLogsBySensor returns ALL_DATA entries for a specific sensor (CouchDB rich query).
func (s *AnomalyDetectionContract) GetLogsBySensor(ctx contractapi.TransactionContextInterface, sensorID string) ([]*LogEntry, error) {
	query := fmt.Sprintf(`{"selector":{"docType":"allData","sensor_id":"%s"}}`, sensorID)
	return s.queryLogs(ctx, query)
}

// GetAnomalyCount returns the number of entries in ANOMALY_DATA.
func (s *AnomalyDetectionContract) GetAnomalyCount(ctx contractapi.TransactionContextInterface) (int, error) {
	anomalies, err := s.GetAllAnomalies(ctx)
	if err != nil {
		return 0, err
	}
	return len(anomalies), nil
}

func (s *AnomalyDetectionContract) queryLogs(ctx contractapi.TransactionContextInterface, queryString string) ([]*LogEntry, error) {
	resultsIterator, err := ctx.GetStub().GetQueryResult(queryString)
	if err != nil {
		prefix := AllDataTable
		if queryString == `{"selector":{"docType":"anomalyData"}}` {
			prefix = AnomalyDataTable
		}
		return s.scanCompositeKey(ctx, prefix)
	}
	defer resultsIterator.Close()

	var logs []*LogEntry
	for resultsIterator.HasNext() {
		queryResponse, err := resultsIterator.Next()
		if err != nil {
			return nil, fmt.Errorf("failed to get next query result: %v", err)
		}

		var logEntry LogEntry
		if err := json.Unmarshal(queryResponse.Value, &logEntry); err != nil {
			return nil, fmt.Errorf("failed to unmarshal log entry: %v", err)
		}
		logs = append(logs, &logEntry)
	}

	return logs, nil
}

// scanCompositeKey reads all entries under a composite-key namespace (ALL_DATA or ANOMALY_DATA).
func (s *AnomalyDetectionContract) scanCompositeKey(ctx contractapi.TransactionContextInterface, prefix string) ([]*LogEntry, error) {
	resultsIterator, err := ctx.GetStub().GetStateByPartialCompositeKey(prefix, []string{})
	if err != nil {
		return nil, fmt.Errorf("failed to get state by partial composite key: %v", err)
	}
	defer resultsIterator.Close()

	var logs []*LogEntry
	for resultsIterator.HasNext() {
		queryResponse, err := resultsIterator.Next()
		if err != nil {
			return nil, fmt.Errorf("failed to get next result: %v", err)
		}

		var logEntry LogEntry
		if err := json.Unmarshal(queryResponse.Value, &logEntry); err != nil {
			return nil, fmt.Errorf("failed to unmarshal log entry: %v", err)
		}
		logs = append(logs, &logEntry)
	}

	return logs, nil
}

func main() {
	anomalyDetectionContract, err := contractapi.NewChaincode(&AnomalyDetectionContract{})
	if err != nil {
		fmt.Printf("Error creating anomaly detection chaincode: %v", err)
		return
	}

	if err := anomalyDetectionContract.Start(); err != nil {
		fmt.Printf("Error starting anomaly detection chaincode: %v", err)
	}
}
