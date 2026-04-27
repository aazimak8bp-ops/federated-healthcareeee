# FedHealth — Federated Learning Healthcare Analytics
https://federated-healthcaree-2.onrender.com/

A production-grade full-stack application demonstrating Federated Learning with Differential Privacy for healthcare analytics, built with Flask + Supabase + vanilla JS.

---

## Project Structure

```
federated_healthcare/
├── backend/
│   ├── app.py                     ← Flask REST API
│   ├── federated.py               ← FL orchestration (FedAvg + Supabase)
│   ├── models.py                  ← Neural Network (real Pima dataset)
│   ├── privacy.py                 ← Differential Privacy (Gaussian)
│   ├── auth.py                    ← User auth (Supabase users table)
│   ├── training_db.py             ← Save training runs to Supabase
│   ├── patient_db.py              ← Patient data (Supabase)
│   ├── supabase_config.py         ← YOUR KEYS (never commit this!)
│   └── supabase_config.example.py ← Template for others to use
├── frontend/
│   ├── index.html                 ← Analytics dashboard
│   └── login.html                 ← Login / register page
├── .gitignore
├── requirements.txt
├── run.py
└── README.md
```

---

## Quick Start

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Set up Supabase
- Create a free project at https://supabase.com
- Copy `supabase_config.example.py` → `supabase_config.py`
- Fill in your Project URL, Anon Key, and Service Role Key
- Run the SQL in `supabase_setup.sql` in your Supabase SQL Editor

### 3. Seed the database
```bash
cd backend
python auth.py        # creates default admin user
python patient_db.py  # seeds 500 patient records
```

### 4. Start the app
```bash
python app.py
```

### 5. Open the dashboard
Navigate to → **http://localhost:5000**

Login with: `admin` / `admin123`

---

## REST API

| Method | Endpoint           | Description                        |
|--------|--------------------|------------------------------------|
| POST   | `/api/auth/login`  | Login                              |
| POST   | `/api/auth/logout` | Logout                             |
| GET    | `/api/auth/me`     | Get current user                   |
| POST   | `/api/train`       | Start federated learning           |
| GET    | `/api/status`      | Live progress (polled every second)|
| GET    | `/api/results`     | Final metrics + privacy report     |
| POST   | `/api/reset`       | Reset state for a new run          |

---

## Supabase Tables

| Table           | What is stored                        |
|-----------------|---------------------------------------|
| `users`         | Login accounts + roles                |
| `training_runs` | Every training session + final stats  |
| `round_metrics` | Accuracy + loss per round             |
| `client_stats`  | Per-hospital results per round        |
| `patient_data`  | Glucose + Blood Pressure records      |

---

## Architecture

```
Frontend (Dashboard + Login)
      │
      ▼
Flask API (app.py)
      │
      ├── Auth → Supabase users table
      │
      └── Background training thread
                │
                ▼
          FedAvg Orchestrator (federated.py)
                │
          ┌─────┴────────────┐
          ▼                  ▼
         H1…H5          Global Model
         local train → FedAvg aggregate
         + DP noise
                │
                ▼
          Supabase (training_runs, round_metrics, client_stats)
```

---

## Privacy Guarantee

Raw patient data **never leaves** each hospital. Only model weights are shared, with calibrated Gaussian noise ensuring no individual's data can be inferred.

---

## Dependencies

| Package   | Purpose                     |
|-----------|-----------------------------|
| Flask     | REST API server             |
| flask-cors| Cross-origin support        |
| numpy     | Matrix ops / NN math        |
| supabase  | Database + auth storage     |
| Chart.js  | Frontend charting (CDN)     |


<img width="956" height="434" alt="image" src="https://github.com/user-attachments/assets/90660943-1ad8-4059-8325-228ff179db51" />

