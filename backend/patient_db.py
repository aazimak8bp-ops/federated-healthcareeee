import random
from supabase_config import supabase_admin


def insert_patient_record(hospital_id: int, glucose: float,
                          blood_pressure: float, outcome: int) -> bool:
    """Insert a single patient record."""
    try:
        supabase_admin.table("patient_data").insert({
            "hospital_id": hospital_id,
            "glucose": glucose,
            "blood_pressure": blood_pressure,
            "outcome": outcome,
        }).execute()
        return True
    except Exception as e:
        print(f"Error inserting patient record: {e}")
        return False


def insert_patient_batch(records: list[dict]) -> bool:
    """
    Insert many patient records at once (faster than one-by-one).

    Each dict must have: hospital_id, glucose, blood_pressure, outcome
    """
    try:
        supabase_admin.table("patient_data").insert(records).execute()
        print(f"Inserted {len(records)} patient records.")
        return True
    except Exception as e:
        print(f"Error inserting patient batch: {e}")
        return False


def get_patients_for_hospital(hospital_id: int) -> list:
    """Fetch all patient records for one hospital."""
    try:
        result = supabase_admin.table("patient_data") \
            .select("*") \
            .eq("hospital_id", hospital_id) \
            .execute()
        return result.data
    except Exception as e:
        print(f"Error fetching patient data: {e}")
        return []


def get_all_patients() -> list:
    """Fetch every patient record (admin / centralized training)."""
    try:
        result = supabase_admin.table("patient_data") \
            .select("*") \
            .execute()
        return result.data
    except Exception as e:
        print(f"Error fetching all patient data: {e}")
        return []


def get_patient_count_per_hospital() -> dict:
    """Return {hospital_id: count} for all hospitals."""
    all_patients = get_all_patients()
    counts = {}
    for p in all_patients:
        hid = p["hospital_id"]
        counts[hid] = counts.get(hid, 0) + 1
    return counts


def seed_demo_data(n_hospitals: int = 5, n_per_hospital: int = 100):
    """
    Generate and insert synthetic patient data for testing.
    Only run this once — it will duplicate data if run again.
    """
    hospital_names = [
        "City General Hospital",
        "St. Mary Medical Center",
        "Green Valley Clinic",
        "Sunrise Health Institute",
        "Northern District Hospital",
    ]

    records = []
    for hospital_id in range(1, n_hospitals + 1):
        for _ in range(n_per_hospital):
            glucose = round(random.uniform(70, 200), 1)
            blood_pressure = round(random.uniform(60, 130), 1)
            # Simple synthetic outcome based on thresholds
            outcome = 1 if (glucose > 140 or blood_pressure > 90) else 0
            records.append({
                "hospital_id": hospital_id,
                "glucose": glucose,
                "blood_pressure": blood_pressure,
                "outcome": outcome,
            })

    print(f"Seeding {len(records)} patient records across {n_hospitals} hospitals...")
    insert_patient_batch(records)
    print("Done seeding demo data.")


if __name__ == "__main__":
    seed_demo_data()
