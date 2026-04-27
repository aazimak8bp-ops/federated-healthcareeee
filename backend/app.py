import os, threading
from datetime import timedelta
from flask import Flask, jsonify, request, send_from_directory, redirect, session
from flask_cors import CORS
from federated import TrainingState, run_federated_training
from auth import (seed_default_admin, login_user, logout_user, register_user,
                  get_current_user, is_logged_in, get_all_users, login_required, admin_required)

FRONTEND_DIR = os.path.join(os.path.dirname(__file__), "..", "frontend")
app = Flask(__name__, static_folder=FRONTEND_DIR, static_url_path="")
CORS(app, supports_credentials=True, origins=["http://localhost:5000","http://127.0.0.1:5000"])
app.secret_key = "fedhealth-2024-secret-key-xyz"
app.permanent_session_lifetime = timedelta(hours=8)
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SECURE"] = False

state = TrainingState()
_thread = None
seed_default_admin()

@app.route("/")
def index():
    if not is_logged_in():
        return redirect("/login")
    return send_from_directory(FRONTEND_DIR, "index.html")

@app.route("/login")
def login_page():
    if is_logged_in():
        return redirect("/")
    return send_from_directory(FRONTEND_DIR, "login.html")

@app.route("/api/auth/login", methods=["POST"])
def api_login():
    body = request.get_json(silent=True) or {}
    username = body.get("username","").strip()
    password = body.get("password","")
    if not username or not password:
        return jsonify({"error":"Username and password required."}), 400
    ok, msg, info = login_user(username, password)
    if not ok:
        return jsonify({"error": msg}), 401
    return jsonify({"message": msg, "user": info}), 200

@app.route("/api/auth/register", methods=["POST"])
def api_register():
    body = request.get_json(silent=True) or {}
    username = body.get("username","").strip()
    password = body.get("password","")
    confirm  = body.get("confirm","")
    if password != confirm:
        return jsonify({"error":"Passwords do not match."}), 400
    ok, msg = register_user(username, password)
    if not ok:
        return jsonify({"error": msg}), 400
    return jsonify({"message": msg}), 201

@app.route("/api/auth/logout", methods=["POST","GET"])
def api_logout():
    logout_user()
    return jsonify({"message":"Logged out."}), 200

@app.route("/api/auth/me")
def api_me():
    user = get_current_user()
    if not user:
        return jsonify({"error":"Not logged in."}), 401
    return jsonify({"user": user}), 200

@app.route("/api/users")
@admin_required
def api_users():
    return jsonify({"users": get_all_users()}), 200

@app.route("/api/train", methods=["POST"])
@login_required
def start_training():
    global _thread
    if state.status == "training":
        return jsonify({"error":"Training in progress."}), 409
    body = request.get_json(silent=True) or {}
    def clamp(v,lo,hi,d):
        try: return max(lo,min(hi,type(d)(v)))
        except: return d
    nc = clamp(body.get("n_clients"),3,5,5)
    nr = clamp(body.get("n_rounds"),5,20,10)
    le = clamp(body.get("local_epochs"),1,20,5)
    lr = clamp(body.get("lr"),1e-4,1.0,0.05)
    nm = clamp(body.get("noise_multiplier"),0.001,1.0,0.01)
    state.reset()
    u = get_current_user()
    username = u["username"] if u else "unknown"
    print(f"  [Train] Starting: clients={nc} rounds={nr} epochs={le} lr={lr} noise={nm} by={username}")
    _thread = threading.Thread(
        target=run_federated_training,
        kwargs=dict(state=state, n_clients=nc, n_rounds=nr, local_epochs=le,
                    lr=lr, noise_multiplier=nm, started_by=username),
        daemon=True
    )
    _thread.start()
    return jsonify({"message":"Started.","started_by":username,
                    "config":{"n_clients":nc,"n_rounds":nr,"local_epochs":le,
                              "lr":lr,"noise_multiplier":nm}}), 202

@app.route("/api/status")
@login_required
def get_status():
    snap = state.snapshot()
    pct = round(snap["current_round"]/snap["total_rounds"]*100) if snap["total_rounds"]>0 else 0
    return jsonify({"status":snap["status"],"current_round":snap["current_round"],
                    "total_rounds":snap["total_rounds"],"progress_pct":pct,
                    "logs":snap["logs"][-30:],"round_metrics":snap["round_metrics"],
                    "client_stats":snap["client_stats"]})

@app.route("/api/results")
@login_required
def get_results():
    snap = state.snapshot()
    if snap["status"] not in ("completed","error"):
        return jsonify({"error":"Not complete yet."}), 425
    return jsonify({"status":snap["status"],"round_metrics":snap["round_metrics"],
                    "client_stats":snap["client_stats"],"privacy_report":snap["privacy_report"],
                    "centralized_accuracy":snap["centralized_accuracy"],
                    "logs":snap["logs"],"error":snap["error"]})

@app.route("/api/reset", methods=["POST"])
@login_required
def reset():
    if state.status == "training":
        return jsonify({"error":"Cannot reset while training."}), 409
    state.reset()
    return jsonify({"message":"Reset."})

if __name__ == "__main__":
    print("="*56)
    print("  Federated Healthcare Analytics — Supabase Edition")
    print("  http://localhost:5000")
    print("="*56)
    app.run(host="0.0.0.0", port=5000, debug=False)
