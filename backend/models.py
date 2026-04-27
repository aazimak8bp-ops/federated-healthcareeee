"""
models.py — Real-data version using Pima Indians Diabetes Dataset
Source: UCI / Kaggle — Blood Pressure + Glucose focused
Dataset: 768 real patient records, freely available via GitHub raw URL
"""

import numpy as np
import urllib.request
import csv
import os
import io
from typing import Optional

# ── Dataset URL (no login required) ──────────────────────────────────────────
DATASET_URL = (
    "https://raw.githubusercontent.com/jbrownlee/Datasets/master/"
    "pima-indians-diabetes.data.csv"
)

# Column indices in raw CSV (no header):
# 0=Pregnancies, 1=Glucose, 2=BloodPressure, 3=SkinThickness,
# 4=Insulin, 5=BMI, 6=DiabetesPedigreeFunction, 7=Age, 8=Outcome
FEATURE_COLS = [1, 2]   # Glucose, BloodPressure  (your BP + Sugar choice)
LABEL_COL    = 8

# Human-readable names for the two features
FEATURE_NAMES = ["Glucose (mg/dL)", "Blood Pressure (mm Hg)"]

# Cache path so we only download once
_CACHE_PATH = os.path.join(os.path.dirname(__file__), "_diabetes_cache.npy")
_CACHE_LABELS = os.path.join(os.path.dirname(__file__), "_diabetes_labels.npy")


# ── Activation helpers ────────────────────────────────────────────────────────

def sigmoid(x: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(x, -500, 500)))

def relu(x: np.ndarray) -> np.ndarray:
    return np.maximum(0, x)

def relu_grad(x: np.ndarray) -> np.ndarray:
    return (x > 0).astype(float)

def binary_cross_entropy(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    eps = 1e-9
    y_pred = np.clip(y_pred, eps, 1 - eps)
    return float(-np.mean(y_true * np.log(y_pred) + (1 - y_true) * np.log(1 - y_pred)))

def accuracy(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    return float(np.mean((y_pred >= 0.5).astype(int) == y_true.astype(int)))


# ── Real dataset loader ───────────────────────────────────────────────────────

def _download_dataset() -> tuple[np.ndarray, np.ndarray]:
    """Download and parse the Pima Indians Diabetes CSV from GitHub."""
    print("  [Data] Downloading Pima Indians Diabetes dataset from UCI/GitHub...")
    try:
        with urllib.request.urlopen(DATASET_URL, timeout=15) as resp:
            raw = resp.read().decode("utf-8")
    except Exception as e:
        raise RuntimeError(
            f"Could not download dataset: {e}\n"
            "Check your internet connection and try again."
        )

    rows = []
    for line in raw.strip().splitlines():
        parts = line.strip().split(",")
        if len(parts) < 9:
            continue
        try:
            row = [float(p) for p in parts]
            rows.append(row)
        except ValueError:
            continue  # skip header lines if any

    data = np.array(rows)
    X = data[:, FEATURE_COLS]   # Glucose + BloodPressure
    y = data[:, LABEL_COL]      # 0 = no diabetes, 1 = diabetes

    # Replace zero values (missing data markers) with column median
    for col in range(X.shape[1]):
        median = np.median(X[X[:, col] > 0, col])
        X[X[:, col] == 0, col] = median

    print(f"  [Data] Loaded {len(X)} real patient records — "
          f"features: {FEATURE_NAMES}")
    return X, y


def load_real_dataset() -> tuple[np.ndarray, np.ndarray]:
    """Load from cache if available, otherwise download."""
    if os.path.exists(_CACHE_PATH) and os.path.exists(_CACHE_LABELS):
        X = np.load(_CACHE_PATH)
        y = np.load(_CACHE_LABELS)
        print(f"  [Data] Loaded {len(X)} records from local cache.")
        return X, y

    X, y = _download_dataset()
    np.save(_CACHE_PATH, X)
    np.save(_CACHE_LABELS, y)
    return X, y


# ── Hospital data splitter ────────────────────────────────────────────────────

def generate_hospital_data(
    hospital_id: int,
    n_samples: int = 150,
    n_features: int = 2,          # kept for API compatibility
    noise_level: float = 0.0,     # not used — real data, no noise added
) -> tuple[np.ndarray, np.ndarray]:
    """
    Split the real dataset into per-hospital shards (non-IID simulation).
    Each hospital gets a different slice of the real data to simulate
    federated data heterogeneity.
    """
    X_all, y_all = load_real_dataset()
    N = len(X_all)

    # Shuffle deterministically per hospital for reproducibility
    rng = np.random.default_rng(hospital_id * 17 + 42)
    idx = rng.permutation(N)

    # Each hospital gets a different n_samples-sized slice
    start = (hospital_id * n_samples) % N
    chosen = np.array([idx[(start + i) % N] for i in range(n_samples)])

    X = X_all[chosen].copy()
    y = y_all[chosen].copy()

    # Normalise features (per-hospital, simulating local preprocessing)
    X = (X - X.mean(0)) / (X.std(0) + 1e-8)

    return X, y


# ── Neural Network ─────────────────────────────────────────────────────────────

class NeuralNetwork:
    """
    Two-layer MLP for binary classification.
    Architecture: input(2) → hidden(16, ReLU) → output(1, Sigmoid)
    Input dim is 2 for BP + Glucose features.
    """

    def __init__(self, input_dim: int = 2, hidden_dim: int = 16, seed: int = 42):
        rng = np.random.default_rng(seed)
        self.W1 = rng.standard_normal((input_dim, hidden_dim)) * np.sqrt(2.0 / input_dim)
        self.b1 = np.zeros(hidden_dim)
        self.W2 = rng.standard_normal((hidden_dim, 1)) * np.sqrt(2.0 / hidden_dim)
        self.b2 = np.zeros(1)

    def get_weights(self) -> list[np.ndarray]:
        return [self.W1.copy(), self.b1.copy(), self.W2.copy(), self.b2.copy()]

    def set_weights(self, weights: list[np.ndarray]) -> None:
        self.W1, self.b1, self.W2, self.b2 = (w.copy() for w in weights)

    def forward(self, X: np.ndarray):
        self._z1 = X @ self.W1 + self.b1
        self._a1 = relu(self._z1)
        self._z2 = self._a1 @ self.W2 + self.b2
        self._a2 = sigmoid(self._z2)
        return self._a2

    def backward(self, X: np.ndarray, y: np.ndarray, lr: float = 0.05) -> None:
        N = X.shape[0]
        y = y.reshape(-1, 1)
        dz2 = (self._a2 - y) / N
        dW2 = self._a1.T @ dz2
        db2 = dz2.sum(axis=0)
        da1 = dz2 @ self.W2.T
        dz1 = da1 * relu_grad(self._z1)
        dW1 = X.T @ dz1
        db1 = dz1.sum(axis=0)
        self.W2 -= lr * dW2
        self.b2 -= lr * db2
        self.W1 -= lr * dW1
        self.b1 -= lr * db1

    def train(
        self,
        X: np.ndarray,
        y: np.ndarray,
        epochs: int = 5,
        lr: float = 0.05,
        batch_size: int = 32,
    ) -> dict:
        N = len(X)
        for _ in range(epochs):
            idx = np.random.permutation(N)
            X, y = X[idx], y[idx]
            for start in range(0, N, batch_size):
                xb = X[start:start + batch_size]
                yb = y[start:start + batch_size]
                self.forward(xb)
                self.backward(xb, yb, lr)

        preds = self.forward(X).ravel()
        return {
            "loss": binary_cross_entropy(y, preds),
            "accuracy": accuracy(y, preds),
        }

    def predict(self, X: np.ndarray) -> np.ndarray:
        return self.forward(X).ravel()
