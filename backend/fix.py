"""
fix.py — Run this once to rewrite all files with working auth.
Place this file in: federated_healthcare\backend\
Run: python fix.py
"""

import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
FRONTEND = os.path.join(BASE, "..", "frontend")

print("=" * 55)
print("  FedHealth — Auth Fix Script")
print("=" * 55)

# ─────────────────────────────────────────────────────────────
# 1. Write auth.py
# ─────────────────────────────────────────────────────────────
auth_code = '''
import json, os
from datetime import datetime
from functools import wraps
from flask import session, jsonify
from werkzeug.security import generate_password_hash, check_password_hash

USERS_FILE = os.path.join(os.path.dirname(__file__), "users.json")

def _load():
    if not os.path.exists(USERS_FILE):
        return {}
    with open(USERS_FILE) as f:
        return json.load(f)

def _save(users):
    with open(USERS_FILE, "w") as f:
        json.dump(users, f, indent=2)

def seed_default_admin():
    users = _load()
    if not users:
        users["admin"] = {
            "username": "admin",
            "password": generate_password_hash("admin123"),
            "role": "admin",
            "created_at": datetime.utcnow().isoformat(),
            "last_login": None,
        }
        _save(users)
        print("  [Auth] Default user created: admin / admin123")

def register_user(username, password):
    username = username.strip().lower()
    if not username or not password:
        return False, "Username and password required."
    if len(username) < 3:
        return False, "Username must be at least 3 characters."
    if len(password) < 6:
        return False, "Password must be at least 6 characters."
    users = _load()
    if username in users:
        return False, "Username already exists."
    users[username] = {
        "username": username,
        "password": generate_password_hash(password),
        "role": "user",
        "created_at": datetime.utcnow().isoformat(),
        "last_login": None,
    }
    _save(users)
    return True, "Account created successfully."

def login_user(username, password):
    username = username.strip().lower()
    users = _load()
    if username not in users:
        return False, "Invalid username or password.", {}
    user = users[username]
    if not check_password_hash(user["password"], password):
        return False, "Invalid username or password.", {}
    users[username]["last_login"] = datetime.utcnow().isoformat()
    _save(users)
    session.permanent = True
    session["user"] = {
        "username": user["username"],
        "role": user["role"],
        "last_login": users[username]["last_login"],
    }
    return True, "Login successful.", session["user"]

def logout_user():
    session.clear()

def get_current_user():
    return session.get("user")

def is_logged_in():
    return "user" in session

def get_all_users():
    users = _load()
    return [{"username": u["username"], "role": u["role"],
             "created_at": u["created_at"], "last_login": u["last_login"]}
            for u in users.values()]

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not is_logged_in():
            return jsonify({"error": "Unauthorized", "redirect": "/login"}), 401
        return f(*args, **kwargs)
    return decorated

def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        user = get_current_user()
        if not user:
            return jsonify({"error": "Unauthorized", "redirect": "/login"}), 401
        if user.get("role") != "admin":
            return jsonify({"error": "Admin access required."}), 403
        return f(*args, **kwargs)
    return decorated
'''.strip()

with open(os.path.join(BASE, "auth.py"), "w") as f:
    f.write(auth_code)
print("[1/4] auth.py written OK")

# ─────────────────────────────────────────────────────────────
# 2. Write app.py
# ─────────────────────────────────────────────────────────────
app_code = '''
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
    nc  = clamp(body.get("n_clients"),3,5,5)
    nr  = clamp(body.get("n_rounds"),5,20,10)
    le  = clamp(body.get("local_epochs"),1,20,5)
    lr  = clamp(body.get("lr"),1e-4,1.0,0.05)
    nm  = clamp(body.get("noise_multiplier"),0.001,1.0,0.01)
    state.reset()
    _thread = threading.Thread(target=run_federated_training,
        kwargs=dict(state=state,n_clients=nc,n_rounds=nr,local_epochs=le,lr=lr,noise_multiplier=nm),daemon=True)
    _thread.start()
    u = get_current_user()
    return jsonify({"message":"Started.","started_by":u["username"],"config":{"n_clients":nc,"n_rounds":nr,"local_epochs":le,"lr":lr,"noise_multiplier":nm}}), 202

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
    print("  Federated Healthcare Analytics")
    print("  http://localhost:5000")
    print("="*56)
    app.run(host="0.0.0.0", port=5000, debug=False)
'''.strip()

with open(os.path.join(BASE, "app.py"), "w") as f:
    f.write(app_code)
print("[2/4] app.py written OK")

# ─────────────────────────────────────────────────────────────
# 3. Write login.html
# ─────────────────────────────────────────────────────────────
login_html = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1.0"/>
<title>FedHealth — Login</title>
<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;600&family=DM+Sans:wght@400;600;700&display=swap" rel="stylesheet"/>
<style>
:root{--bg:#f0f7f2;--surface:#fff;--surface2:#e8f5ec;--border:#b6dcc2;--accent:#1a9e50;--accent2:#0f7a3a;--text:#0d2b18;--muted:#5a8a6e;--red:#d63b55}
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:'DM Sans',sans-serif;background:var(--bg);min-height:100vh;display:flex;flex-direction:column;align-items:center;justify-content:center;padding:24px}
body::before{content:'';position:fixed;inset:0;background-image:linear-gradient(rgba(26,158,80,.07) 1px,transparent 1px),linear-gradient(90deg,rgba(26,158,80,.07) 1px,transparent 1px);background-size:48px 48px;pointer-events:none}
.brand{display:flex;align-items:center;gap:12px;margin-bottom:28px;z-index:1}
.brand-icon{width:46px;height:46px;background:linear-gradient(135deg,var(--accent),var(--accent2));border-radius:12px;display:flex;align-items:center;justify-content:center;font-size:22px}
.brand-name{font-family:'IBM Plex Mono',monospace;font-size:18px;font-weight:600;color:var(--accent);letter-spacing:.08em;text-transform:uppercase}
.brand-sub{font-size:12px;color:var(--muted);margin-top:2px}
.card{background:#fff;border:1px solid var(--border);border-radius:16px;padding:32px 36px;width:100%;max-width:400px;z-index:1;box-shadow:0 4px 32px rgba(26,158,80,.1)}
.tabs{display:flex;gap:4px;background:var(--surface2);border-radius:8px;padding:4px;margin-bottom:24px}
.tab{flex:1;padding:9px;text-align:center;font-family:'IBM Plex Mono',monospace;font-size:11px;font-weight:600;letter-spacing:.05em;text-transform:uppercase;border-radius:6px;cursor:pointer;color:var(--muted);border:none;background:transparent;transition:all .2s}
.tab.active{background:#fff;color:var(--accent);box-shadow:0 1px 4px rgba(26,158,80,.15)}
.form-group{margin-bottom:16px}
.form-group label{display:block;font-family:'IBM Plex Mono',monospace;font-size:10px;text-transform:uppercase;letter-spacing:.1em;color:var(--muted);margin-bottom:6px}
.form-group input{width:100%;padding:11px 14px;background:var(--surface2);border:1.5px solid var(--border);border-radius:8px;font-size:14px;color:var(--text);outline:none;transition:border-color .2s;font-family:'DM Sans',sans-serif}
.form-group input:focus{border-color:var(--accent);background:#fff}
.form-group input::placeholder{color:var(--muted)}
.btn{width:100%;padding:13px;background:linear-gradient(135deg,var(--accent2),var(--accent));color:#fff;font-family:'IBM Plex Mono',monospace;font-size:13px;font-weight:600;letter-spacing:.06em;text-transform:uppercase;border:none;border-radius:8px;cursor:pointer;margin-top:6px;display:flex;align-items:center;justify-content:center;gap:10px;transition:all .2s;box-shadow:0 0 20px rgba(26,158,80,.2)}
.btn:hover:not(:disabled){transform:translateY(-1px);box-shadow:0 4px 24px rgba(26,158,80,.35)}
.btn:disabled{opacity:.6;cursor:not-allowed;transform:none}
.alert{padding:11px 14px;border-radius:8px;font-size:13px;margin-bottom:14px;display:none;align-items:center;gap:8px;font-family:'IBM Plex Mono',monospace}
.alert.show-error{display:flex;background:rgba(214,59,85,.08);border:1px solid rgba(214,59,85,.3);color:var(--red)}
.alert.show-success{display:flex;background:rgba(26,158,80,.08);border:1px solid rgba(26,158,80,.3);color:var(--accent2)}
.spinner{width:14px;height:14px;border:2px solid rgba(255,255,255,.3);border-top-color:#fff;border-radius:50%;animation:spin .6s linear infinite;display:none}
@keyframes spin{to{transform:rotate(360deg)}}
.hint-box{background:var(--surface2);border:1px solid var(--border);border-radius:8px;padding:12px 14px;margin-top:18px;font-family:'IBM Plex Mono',monospace;font-size:11px;color:var(--muted)}
.hint-box strong{color:var(--accent);font-size:10px;text-transform:uppercase;letter-spacing:.1em;display:block;margin-bottom:6px}
.hint-row{display:flex;justify-content:space-between;margin-bottom:4px}
.hint-val{color:var(--text);font-weight:600}
.strength-bar{height:3px;background:var(--border);border-radius:2px;margin-top:5px;overflow:hidden}
.strength-fill{height:100%;border-radius:2px;width:0%;transition:all .3s}
</style>
</head>
<body>
<div class="brand">
  <div class="brand-icon">&#127973;</div>
  <div>
    <div class="brand-name">FedHealth</div>
    <div class="brand-sub">Federated Learning Healthcare Analytics</div>
  </div>
</div>

<div class="card">
  <div class="tabs">
    <button class="tab active" id="tab-login" onclick="switchTab('login')">&#128274; Login</button>
    <button class="tab" id="tab-reg" onclick="switchTab('register')">&#43; Register</button>
  </div>

  <div class="alert" id="alert"></div>

  <!-- LOGIN -->
  <div id="login-section">
    <div class="form-group">
      <label>Username</label>
      <input type="text" id="l-user" placeholder="Enter username" autocomplete="username"/>
    </div>
    <div class="form-group">
      <label>Password</label>
      <input type="password" id="l-pass" placeholder="Enter password" autocomplete="current-password" onkeydown="if(event.key==='Enter')doLogin()"/>
    </div>
    <button class="btn" id="btn-login" onclick="doLogin()">
      <span class="spinner" id="spin-login"></span>
      <span id="lbl-login">&#128274; Sign In</span>
    </button>
    <div class="hint-box">
      <strong>&#128273; Default Credentials</strong>
      <div class="hint-row"><span>Username</span><span class="hint-val">admin</span></div>
      <div class="hint-row"><span>Password</span><span class="hint-val">admin123</span></div>
    </div>
  </div>

  <!-- REGISTER -->
  <div id="register-section" style="display:none">
    <div class="form-group">
      <label>Username</label>
      <input type="text" id="r-user" placeholder="Min 3 characters" autocomplete="username"/>
    </div>
    <div class="form-group">
      <label>Password</label>
      <input type="password" id="r-pass" placeholder="Min 6 characters" autocomplete="new-password" oninput="checkStr(this.value)"/>
      <div class="strength-bar"><div class="strength-fill" id="str-fill"></div></div>
      <div style="font-size:11px;color:var(--muted);margin-top:4px;font-family:'IBM Plex Mono',monospace" id="str-lbl">Enter a password</div>
    </div>
    <div class="form-group">
      <label>Confirm Password</label>
      <input type="password" id="r-confirm" placeholder="Repeat password" autocomplete="new-password" onkeydown="if(event.key==='Enter')doRegister()"/>
    </div>
    <button class="btn" id="btn-reg" onclick="doRegister()">
      <span class="spinner" id="spin-reg"></span>
      <span id="lbl-reg">&#10003; Create Account</span>
    </button>
  </div>
</div>

<script>
function switchTab(t) {
  document.getElementById('login-section').style.display    = t==='login'    ? 'block' : 'none';
  document.getElementById('register-section').style.display = t==='register' ? 'block' : 'none';
  document.getElementById('tab-login').classList.toggle('active', t==='login');
  document.getElementById('tab-reg').classList.toggle('active',   t==='register');
  clearAlert();
}

function showAlert(msg, type) {
  const a = document.getElementById('alert');
  a.textContent = (type==='error' ? '✕ ' : '✓ ') + msg;
  a.className = 'alert show-' + type;
}
function clearAlert() {
  document.getElementById('alert').className = 'alert';
}

function checkStr(p) {
  let s=0;
  if(p.length>=6)s++; if(p.length>=10)s++;
  if(/[A-Z]/.test(p))s++; if(/[0-9]/.test(p))s++;
  if(/[^A-Za-z0-9]/.test(p))s++;
  const f=document.getElementById('str-fill');
  const cols=['#d63b55','#e08c00','#e08c00','#1a9e50','#0f7a3a'];
  const labs=['Very Weak','Weak','Fair','Strong','Very Strong'];
  f.style.width=(s/5*100)+'%';
  f.style.background=cols[s-1]||'#d63b55';
  document.getElementById('str-lbl').textContent=s>0?labs[s-1]:'Enter a password';
}

async function doLogin() {
  clearAlert();
  const user = document.getElementById('l-user').value.trim();
  const pass = document.getElementById('l-pass').value;
  if(!user||!pass){ showAlert('Please enter username and password.','error'); return; }

  const btn=document.getElementById('btn-login');
  document.getElementById('spin-login').style.display='block';
  document.getElementById('lbl-login').textContent='Signing in...';
  btn.disabled=true;

  try {
    const res = await fetch('/api/auth/login', {
      method:'POST',
      headers:{'Content-Type':'application/json'},
      body: JSON.stringify({username:user, password:pass})
    });
    const data = await res.json();
    if(res.ok) {
      showAlert('Login successful! Redirecting...','success');
      setTimeout(()=>{ window.location.href='/'; }, 700);
    } else {
      showAlert(data.error||'Login failed.','error');
      btn.disabled=false;
      document.getElementById('spin-login').style.display='none';
      document.getElementById('lbl-login').textContent='Sign In';
    }
  } catch(e) {
    showAlert('Cannot reach server. Make sure Flask is running.','error');
    btn.disabled=false;
    document.getElementById('spin-login').style.display='none';
    document.getElementById('lbl-login').textContent='Sign In';
  }
}

async function doRegister() {
  clearAlert();
  const user    = document.getElementById('r-user').value.trim();
  const pass    = document.getElementById('r-pass').value;
  const confirm = document.getElementById('r-confirm').value;
  if(!user||!pass||!confirm){ showAlert('All fields are required.','error'); return; }
  if(pass!==confirm){ showAlert('Passwords do not match.','error'); return; }
  if(pass.length<6){ showAlert('Password must be at least 6 characters.','error'); return; }

  const btn=document.getElementById('btn-reg');
  document.getElementById('spin-reg').style.display='block';
  document.getElementById('lbl-reg').textContent='Creating...';
  btn.disabled=true;

  try {
    const res = await fetch('/api/auth/register', {
      method:'POST',
      headers:{'Content-Type':'application/json'},
      body: JSON.stringify({username:user, password:pass, confirm:confirm})
    });
    const data = await res.json();
    if(res.ok) {
      showAlert('Account created! You can now log in.','success');
      setTimeout(()=>switchTab('login'), 1500);
    } else {
      showAlert(data.error||'Registration failed.','error');
    }
  } catch(e) {
    showAlert('Cannot reach server.','error');
  }
  btn.disabled=false;
  document.getElementById('spin-reg').style.display='none';
  document.getElementById('lbl-reg').textContent='Create Account';
}
</script>
</body>
</html>"""

with open(os.path.join(FRONTEND, "login.html"), "w", encoding="utf-8") as f:
    f.write(login_html)
print("[3/4] login.html written OK")

# ─────────────────────────────────────────────────────────────
# 4. Write index.html (full rebuild with auth)
# ─────────────────────────────────────────────────────────────
idx_path = os.path.join(FRONTEND, "index.html")
with open(idx_path, "r", encoding="utf-8") as f:
    idx = f.read()

# Inject auth check + logout into the DOMContentLoaded init
OLD_INIT = "window.addEventListener('DOMContentLoaded',initCharts);"
# Also handle the already-async version
OLD_INIT2 = "window.addEventListener('DOMContentLoaded', async function(){"
NEW_INIT = ("window.addEventListener('DOMContentLoaded', async function(){\n"
  "  try {\n"
  "    const r = await fetch('/api/auth/me');\n"
  "    if(!r.ok){ window.location.href='/login'; return; }\n"
  "    const d = await r.json();\n"
  "    const u = d.user;\n"
  "    const badge = document.getElementById('user-info');\n"
  "    if(badge) badge.textContent = String.fromCodePoint(0x1F464)+' '+u.username+' ('+u.role+')';\n"
  "  } catch(e){ window.location.href='/login'; return; }\n"
  "  initCharts();\n"
  "});\n\n"
  "async function doLogout(){\n"
  "  if(!confirm('Logout from FedHealth?')) return;\n"
  "  await fetch('/api/auth/logout',{method:'POST'});\n"
  "  window.location.href='/login';\n"
  "}")

# index.html may already have async auth init — check both cases
if 'doLogout' in idx:
    print('[4/4] index.html already has auth/logout code - OK')
elif OLD_INIT in idx:
    idx = idx.replace(OLD_INIT, NEW_INIT, 1)
    print("[4/4] index.html auth init injected OK")
else:
    print("[4/4] WARNING: Could not find init hook in index.html")
    print("      You may need to re-download index.html from the chat.")

# Inject logout button into header if not already there
if 'user-info' not in idx:
    OLD_HDR = '<div class="header-meta">'
    NEW_HDR = ('<div class="header-meta">'
               '<span id="user-info" style="font-family:var(--mono);font-size:11px;'
               'color:var(--muted);background:var(--surface2);border:1px solid var(--border);'
               'padding:4px 12px;border-radius:20px">loading...</span>')
    idx = idx.replace(OLD_HDR, NEW_HDR, 1)

    # Add logout button before closing header-meta div — find status-badge and add after
    idx = idx.replace(
        '</div>\n</header>',
        '<button onclick="doLogout()" style="padding:5px 14px;background:transparent;'
        'border:1px solid var(--border);border-radius:6px;font-family:var(--mono);'
        'font-size:11px;color:var(--muted);cursor:pointer;transition:all .2s;'
        'margin-left:6px" onmouseover="this.style.color=\'#d63b55\';this.style.borderColor=\'#d63b55\'" '
        'onmouseout="this.style.color=\'var(--muted)\';this.style.borderColor=\'var(--border)\'">'
        '&#10005; Logout</button>\n  </div>\n</header>', 1)
    print("      Logout button injected into header")

with open(idx_path, "w", encoding="utf-8") as f:
    f.write(idx)
print("      index.html saved OK")

print()
print("=" * 55)
print("  Fix complete! Now run:")
print()
print("    python app.py")
print()
print("  Then open: http://localhost:5000")
print("  Login with: admin / admin123")
print("=" * 55)
