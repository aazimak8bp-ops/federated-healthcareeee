"""
federated.py — Federated Learning orchestration (Real Data + Supabase)
Saves every training run, round metric, and client stat to Supabase.
"""

import time
import threading
import numpy as np
from typing import Optional

from models import NeuralNetwork, generate_hospital_data, accuracy, binary_cross_entropy, FEATURE_NAMES
from privacy import add_gaussian_noise, privacy_budget_report
from training_db import (
    start_training_run, save_round_metrics,
    save_client_stats, complete_training_run, fail_training_run
)


# ── Hospital Client ────────────────────────────────────────────────────────────

class HospitalClient:
    NAMES = [
        "City General Hospital",
        "Metro Health Centre",
        "St. Mary's Medical",
        "Regional Heart Institute",
        "University Hospital",
    ]

    def __init__(self, client_id: int, n_samples: int = 150, n_features: int = 2):
        self.client_id = client_id
        self.name = self.NAMES[client_id % len(self.NAMES)]
        self.X, self.y = generate_hospital_data(
            hospital_id=client_id,
            n_samples=n_samples,
            n_features=n_features,
        )
        self.n_samples = len(self.X)
        self.model = NeuralNetwork(input_dim=2)
        self.contribution = self.n_samples

    def receive_global_weights(self, weights):
        self.model.set_weights(weights)

    def local_train(self, epochs: int = 5, lr: float = 0.05) -> dict:
        stats = self.model.train(self.X, self.y, epochs=epochs, lr=lr)
        return {
            "client_id": self.client_id,
            "name": self.name,
            "weights": self.model.get_weights(),
            "n_samples": self.n_samples,
            **stats,
        }


# ── FedAvg ─────────────────────────────────────────────────────────────────────

def federated_average(client_updates: list) -> list:
    total = sum(u["n_samples"] for u in client_updates)
    n_layers = len(client_updates[0]["weights"])
    return [
        sum(u["weights"][i] * (u["n_samples"] / total) for u in client_updates)
        for i in range(n_layers)
    ]


def evaluate_global_model(global_model, clients) -> dict:
    X_all = np.vstack([c.X for c in clients])
    y_all = np.hstack([c.y for c in clients])
    preds = global_model.predict(X_all)
    return {
        "accuracy": accuracy(y_all, preds),
        "loss": binary_cross_entropy(y_all, preds),
    }


def evaluate_centralized_baseline(clients) -> float:
    X_all = np.vstack([c.X for c in clients])
    y_all = np.hstack([c.y for c in clients])
    m = NeuralNetwork(input_dim=2)
    m.train(X_all, y_all, epochs=30, lr=0.05)
    return accuracy(y_all, m.predict(X_all))


# ── Training State (thread-safe) ───────────────────────────────────────────────

class TrainingState:
    def __init__(self):
        self.lock = threading.Lock()
        self.reset()

    def reset(self):
        with self.lock:
            self.status = "idle"
            self.current_round = 0
            self.total_rounds = 0
            self.logs = []
            self.round_metrics = []
            self.client_stats = []
            self.privacy_report = {}
            self.centralized_accuracy = None
            self.error = None

    def log(self, msg: str):
        ts = time.strftime("%H:%M:%S")
        with self.lock:
            self.logs.append(f"[{ts}] {msg}")

    def snapshot(self) -> dict:
        with self.lock:
            return {
                "status": self.status,
                "current_round": self.current_round,
                "total_rounds": self.total_rounds,
                "logs": list(self.logs),
                "round_metrics": list(self.round_metrics),
                "client_stats": list(self.client_stats),
                "privacy_report": dict(self.privacy_report),
                "centralized_accuracy": self.centralized_accuracy,
                "error": self.error,
            }


# ── Main Training Loop ─────────────────────────────────────────────────────────

def run_federated_training(
    state: TrainingState,
    n_clients: int = 5,
    n_rounds: int = 10,
    local_epochs: int = 5,
    lr: float = 0.05,
    noise_multiplier: float = 0.01,
    clip_norm: float = 1.0,
    started_by: str = "admin",
):
    run_id = None
    try:
        state.log("Initialising Federated Learning — Real Data + Supabase Mode")
        state.log(f"Features: {FEATURE_NAMES[0]} + {FEATURE_NAMES[1]}")

        # ── Save run to Supabase ──
        run_id = start_training_run(
            started_by=started_by,
            config={
                "n_clients": n_clients,
                "n_rounds": n_rounds,
                "local_epochs": local_epochs,
                "lr": lr,
                "noise_multiplier": noise_multiplier,
            }
        )
        state.log(f"Supabase run ID: {run_id}")

        clients = [
            HospitalClient(i, n_samples=150, n_features=2)
            for i in range(n_clients)
        ]
        for c in clients:
            state.log(f"  → {c.name}: {c.n_samples} patient records")

        global_model = NeuralNetwork(input_dim=2, seed=0)
        global_weights = global_model.get_weights()

        state.log("Computing centralised baseline...")
        centralized_acc = evaluate_centralized_baseline(clients)
        with state.lock:
            state.centralized_accuracy = round(centralized_acc, 4)
        state.log(f"Centralised baseline: {centralized_acc:.2%}")

        with state.lock:
            state.status = "training"
            state.total_rounds = n_rounds

        for rnd in range(1, n_rounds + 1):
            round_start = time.time()
            state.log(f"┌── Round {rnd}/{n_rounds} ──")

            for client in clients:
                client.receive_global_weights(global_weights)

            client_updates = []
            round_client_stats = []

            for client in clients:
                update = client.local_train(epochs=local_epochs, lr=lr)
                noisy_weights = add_gaussian_noise(
                    update["weights"],
                    noise_multiplier=noise_multiplier,
                    clip_norm=clip_norm,
                    seed=rnd * 100 + client.client_id,
                )
                update["weights"] = noisy_weights
                state.log(f"│  {client.name}: acc={update['accuracy']:.2%} loss={update['loss']:.4f}")

                round_client_stats.append({
                    "id": client.client_id,
                    "name": client.name,
                    "accuracy": round(update["accuracy"], 4),
                    "loss": round(update["loss"], 4),
                    "n_samples": client.n_samples,
                })
                client_updates.append(update)

                # ── Save per-hospital stat to Supabase ──
                if run_id:
                    save_client_stats(
                        run_id=run_id,
                        round_number=rnd,
                        hospital_id=client.client_id,
                        hospital_name=client.name,
                        accuracy=round(update["accuracy"], 4),
                        loss=round(update["loss"], 4),
                        n_samples=client.n_samples,
                    )

            global_weights = federated_average(client_updates)
            global_model.set_weights(global_weights)
            metrics = evaluate_global_model(global_model, clients)
            elapsed = time.time() - round_start

            state.log(f"│  Global → acc={metrics['accuracy']:.2%} loss={metrics['loss']:.4f} ({elapsed:.1f}s)")
            state.log(f"└{'─' * 47}")

            # ── Save round metrics to Supabase ──
            if run_id:
                save_round_metrics(
                    run_id=run_id,
                    round_number=rnd,
                    accuracy=round(metrics["accuracy"], 4),
                    loss=round(metrics["loss"], 4),
                )

            with state.lock:
                state.current_round = rnd
                state.round_metrics.append({
                    "round": rnd,
                    "accuracy": round(metrics["accuracy"], 4),
                    "loss": round(metrics["loss"], 4),
                    "clients": round_client_stats,
                })
                state.client_stats = round_client_stats

            time.sleep(0.8)

        priv = privacy_budget_report(noise_multiplier, n_rounds, n_clients)
        final_acc = state.round_metrics[-1]["accuracy"]

        # ── Mark run complete in Supabase ──
        if run_id:
            complete_training_run(run_id, final_metrics={
                "final_accuracy": final_acc,
                "centralized_accuracy": state.centralized_accuracy,
                "epsilon": priv["epsilon"],
                "delta": priv["delta"],
            })

        with state.lock:
            state.privacy_report = priv
            state.status = "completed"

        state.log("═" * 48)
        state.log("✓ Federated Learning complete! Saved to Supabase.")
        state.log(f"  Final accuracy: {final_acc:.2%}")
        state.log(f"  Privacy budget: ε ≈ {priv['epsilon']}, δ = {priv['delta']}")

    except Exception as exc:
        if run_id:
            fail_training_run(run_id, reason=str(exc))
        with state.lock:
            state.status = "error"
            state.error = str(exc)
        state.log(f"ERROR: {exc}")
        raise
