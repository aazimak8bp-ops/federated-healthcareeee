"""
HOW TO USE SUPABASE IN YOUR FEDERATED TRAINING LOOP
=====================================================
Replace your old users.json / in-memory storage with these calls.
"""

from auth import login_user, ensure_admin_exists
from training_db import (
    start_training_run, save_round_metrics,
    save_client_stats, complete_training_run,
    fail_training_run
)
from patient_db import get_patients_for_hospital, seed_demo_data


# ── 1. On app startup ───────────────────────────────────────────────
def on_startup():
    ensure_admin_exists()        # creates admin/admin123 if missing
    # seed_demo_data()           # uncomment ONCE to populate test data


# ── 2. Login (replace your users.json check) ────────────────────────
def handle_login(username, password):
    result = login_user(username, password)
    if result["success"]:
        print(f"Welcome, {result['user']['username']}!")
        return result["user"]
    else:
        print(f"Login failed: {result['error']}")
        return None


# ── 3. When user clicks "Start Training" ────────────────────────────
def run_federated_training(logged_in_user, config):
    """
    config = {
        "n_clients": 5,
        "n_rounds": 10,
        "local_epochs": 3,
        "lr": 0.01,
        "noise_multiplier": 1.1,
    }
    """
    run_id = start_training_run(
        started_by=logged_in_user["username"],
        config=config
    )
    if not run_id:
        print("Could not start training run.")
        return

    try:
        for round_num in range(1, config["n_rounds"] + 1):
            print(f"\n── Round {round_num} ──")

            round_accuracy = 0.0
            round_loss = 0.0

            for hospital_id in range(1, config["n_clients"] + 1):
                # Get this hospital's patients from Supabase
                patients = get_patients_for_hospital(hospital_id)

                # ↓↓ YOUR EXISTING LOCAL TRAINING CODE GOES HERE ↓↓
                # model.fit(patients)
                # acc, loss = model.evaluate(...)

                # Simulated results for this example:
                acc = 0.70 + round_num * 0.02
                loss = 1.0 - round_num * 0.05

                save_client_stats(
                    run_id=run_id,
                    round_number=round_num,
                    hospital_id=hospital_id,
                    hospital_name=f"Hospital {hospital_id}",
                    accuracy=acc,
                    loss=loss,
                    n_samples=len(patients),
                )
                round_accuracy += acc
                round_loss += loss

            avg_acc = round_accuracy / config["n_clients"]
            avg_loss = round_loss / config["n_clients"]

            save_round_metrics(run_id, round_num, avg_acc, avg_loss)
            print(f"Round {round_num}: acc={avg_acc:.3f}, loss={avg_loss:.3f}")

        complete_training_run(run_id, final_metrics={
            "final_accuracy": avg_acc,
            "centralized_accuracy": avg_acc * 1.02,
            "epsilon": 3.5,
            "delta": 1e-5,
        })
        print(f"\nTraining complete! Run ID: {run_id}")

    except Exception as e:
        fail_training_run(run_id, reason=str(e))
        raise


# ── Quick test ──────────────────────────────────────────────────────
if __name__ == "__main__":
    on_startup()

    user = handle_login("admin", "admin123")
    if user:
        run_federated_training(user, config={
            "n_clients": 3,
            "n_rounds": 5,
            "local_epochs": 3,
            "lr": 0.01,
            "noise_multiplier": 1.1,
        })
