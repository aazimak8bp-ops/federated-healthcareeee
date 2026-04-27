from datetime import datetime
from supabase_config import supabase_admin


# ─────────────────────────────────────────────
# TRAINING RUNS
# ─────────────────────────────────────────────

def start_training_run(started_by: str, config: dict) -> str | None:
    """
    Insert a new training run row and return its UUID.

    config keys: n_clients, n_rounds, local_epochs, lr,
                 noise_multiplier
    """
    try:
        result = supabase_admin.table("training_runs").insert({
            "started_by": started_by,
            "status": "training",
            "n_clients": config.get("n_clients"),
            "n_rounds": config.get("n_rounds"),
            "local_epochs": config.get("local_epochs"),
            "lr": config.get("lr"),
            "noise_multiplier": config.get("noise_multiplier"),
        }).execute()
        run_id = result.data[0]["id"]
        print(f"Training run started: {run_id}")
        return run_id
    except Exception as e:
        print(f"Error starting training run: {e}")
        return None


def complete_training_run(run_id: str, final_metrics: dict) -> bool:
    """
    Mark a training run as completed and save final metrics.

    final_metrics keys: final_accuracy, centralized_accuracy,
                        epsilon, delta
    """
    try:
        supabase_admin.table("training_runs").update({
            "status": "completed",
            "completed_at": datetime.utcnow().isoformat(),
            "final_accuracy": final_metrics.get("final_accuracy"),
            "centralized_accuracy": final_metrics.get("centralized_accuracy"),
            "epsilon": final_metrics.get("epsilon"),
            "delta": final_metrics.get("delta"),
        }).eq("id", run_id).execute()
        print(f"Training run {run_id} completed.")
        return True
    except Exception as e:
        print(f"Error completing training run: {e}")
        return False


def fail_training_run(run_id: str, reason: str = "error") -> bool:
    """Mark a training run as failed."""
    try:
        supabase_admin.table("training_runs").update({
            "status": f"failed: {reason}",
            "completed_at": datetime.utcnow().isoformat(),
        }).eq("id", run_id).execute()
        return True
    except Exception as e:
        print(f"Error marking run as failed: {e}")
        return False


def get_all_training_runs() -> list:
    """Fetch all training runs, newest first."""
    try:
        result = supabase_admin.table("training_runs") \
            .select("*") \
            .order("started_at", desc=True) \
            .execute()
        return result.data
    except Exception as e:
        print(f"Error fetching training runs: {e}")
        return []


# ─────────────────────────────────────────────
# ROUND METRICS
# ─────────────────────────────────────────────

def save_round_metrics(run_id: str, round_number: int,
                       accuracy: float, loss: float) -> bool:
    """Save accuracy and loss for one federated round."""
    try:
        supabase_admin.table("round_metrics").insert({
            "run_id": run_id,
            "round_number": round_number,
            "accuracy": accuracy,
            "loss": loss,
        }).execute()
        return True
    except Exception as e:
        print(f"Error saving round metrics: {e}")
        return False


def get_round_metrics(run_id: str) -> list:
    """Fetch all round metrics for a given training run."""
    try:
        result = supabase_admin.table("round_metrics") \
            .select("*") \
            .eq("run_id", run_id) \
            .order("round_number") \
            .execute()
        return result.data
    except Exception as e:
        print(f"Error fetching round metrics: {e}")
        return []


# ─────────────────────────────────────────────
# CLIENT / HOSPITAL STATS
# ─────────────────────────────────────────────

def save_client_stats(run_id: str, round_number: int,
                      hospital_id: int, hospital_name: str,
                      accuracy: float, loss: float,
                      n_samples: int) -> bool:
    """Save per-hospital results for one round."""
    try:
        supabase_admin.table("client_stats").insert({
            "run_id": run_id,
            "round_number": round_number,
            "hospital_id": hospital_id,
            "hospital_name": hospital_name,
            "accuracy": accuracy,
            "loss": loss,
            "n_samples": n_samples,
        }).execute()
        return True
    except Exception as e:
        print(f"Error saving client stats: {e}")
        return False


def get_client_stats(run_id: str) -> list:
    """Fetch all per-hospital stats for a given training run."""
    try:
        result = supabase_admin.table("client_stats") \
            .select("*") \
            .eq("run_id", run_id) \
            .order("round_number") \
            .execute()
        return result.data
    except Exception as e:
        print(f"Error fetching client stats: {e}")
        return []
