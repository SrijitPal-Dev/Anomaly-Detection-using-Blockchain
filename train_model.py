#!/usr/bin/env python3
"""
Train and save a pretrained Isolation Forest model for anomaly detection.
This model will be used by the subscriber for immediate anomaly detection.
"""

import numpy as np
from sklearn.ensemble import IsolationForest
import joblib
import os

# Configuration
MODEL_FILE = "anomaly_detector_model.joblib"
CONTAMINATION = 0.2
N_ESTIMATORS = 100

def generate_training_data(num_samples=1000):
    """Generate synthetic training data with normal sensor readings."""
    print(f"Generating {num_samples} training samples...")
    
    # Normal sensor reading ranges (based on publisher's normal values)
    base_temp = 25.0
    base_humidity = 50.0
    base_pressure = 1013.25
    
    training_data = []
    for _ in range(num_samples):
        # Generate normal sensor readings with small variations
        temperature = base_temp + np.random.uniform(-2, 2)
        humidity = base_humidity + np.random.uniform(-5, 5)
        pressure = base_pressure + np.random.uniform(-5, 5)
        
        training_data.append([temperature, humidity, pressure])
    
    return np.array(training_data)

def train_model():
    """Train Isolation Forest model and save it."""
    print("=" * 60)
    print("Training Isolation Forest Model for Anomaly Detection")
    print("=" * 60)
    
    # Generate training data
    training_data = generate_training_data(num_samples=1000)
    
    print(f"\nTraining data shape: {training_data.shape}")
    print(f"Sample data points:")
    print(f"  Temperature range: {training_data[:, 0].min():.2f} - {training_data[:, 0].max():.2f}°C")
    print(f"  Humidity range: {training_data[:, 1].min():.2f} - {training_data[:, 1].max():.2f}%")
    print(f"  Pressure range: {training_data[:, 2].min():.2f} - {training_data[:, 2].max():.2f} hPa")
    
    # Initialize and train model
    print(f"\nInitializing Isolation Forest...")
    print(f"  Contamination: {CONTAMINATION} (20%)")
    print(f"  Number of estimators: {N_ESTIMATORS}")
    
    model = IsolationForest(
        contamination=CONTAMINATION,
        random_state=42,
        n_estimators=N_ESTIMATORS
    )
    
    print("Training model...")
    model.fit(training_data)
    print("✓ Model trained successfully!")
    
    # Test the model
    print("\nTesting model with sample data...")
    test_samples = np.array([
        [25.0, 50.0, 1013.25],  # Normal
        [45.0, 50.0, 1013.25],  # High temp (anomaly)
        [5.0, 50.0, 1013.25],   # Low temp (anomaly)
        [25.0, 90.0, 1013.25],  # High humidity (anomaly)
        [25.0, 10.0, 1013.25],  # Low humidity (anomaly)
    ])
    
    predictions = model.predict(test_samples)
    scores = model.score_samples(test_samples)
    
    print("\nTest Results:")
    for i, (sample, pred, score) in enumerate(zip(test_samples, predictions, scores)):
        status = "ANOMALY" if pred == -1 else "NORMAL"
        print(f"  Sample {i+1}: Temp={sample[0]:.1f}°C, Hum={sample[1]:.1f}%, Press={sample[2]:.1f} hPa")
        print(f"    → {status} (Score: {score:.4f})")
    
    # Save model
    print(f"\nSaving model to {MODEL_FILE}...")
    joblib.dump(model, MODEL_FILE)
    print(f"✓ Model saved successfully!")
    
    # Get file size
    file_size = os.path.getsize(MODEL_FILE) / 1024  # KB
    print(f"  Model file size: {file_size:.2f} KB")
    
    print("\n" + "=" * 60)
    print("Model training complete!")
    print("=" * 60)
    print(f"\nThe subscriber will automatically load this model on startup.")
    print(f"Delete {MODEL_FILE} if you want to retrain the model.")

if __name__ == "__main__":
    train_model()





