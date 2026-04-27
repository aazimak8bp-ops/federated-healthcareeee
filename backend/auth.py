import hashlib
from datetime import datetime
from functools import wraps
from flask import session, jsonify
from supabase_config import supabase_admin


def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()


def seed_default_admin():
    user = get_user_by_username("admin")
    if not user:
        create_user("admin", "admin123", role="admin")
        print("Default admin created: admin / admin123")


def create_user(username: str, password: str, role: str = "user") -> dict:
    try:
        result = supabase_admin.table("users").insert({
            "username": username,
            "password": hash_password(password),
            "role": role
        }).execute()
        return {"success": True, "user": result.data[0]}
    except Exception as e:
        return {"success": False, "error": str(e)}


def login_user(username: str, password: str):
    """Returns (ok: bool, message: str, user_info: dict|None)"""
    try:
        result = supabase_admin.table("users") \
            .select("*") \
            .eq("username", username) \
            .eq("password", hash_password(password)) \
            .execute()

        if not result.data:
            return False, "Invalid username or password.", None

        user = result.data[0]
        supabase_admin.table("users").update({
            "last_login": datetime.utcnow().isoformat()
        }).eq("id", user["id"]).execute()

        session.permanent = True
        session["user"] = {
            "id": user["id"],
            "username": user["username"],
            "role": user["role"],
        }
        return True, "Login successful.", session["user"]
    except Exception as e:
        return False, str(e), None


def logout_user():
    session.clear()


def register_user(username: str, password: str):
    """Returns (ok: bool, message: str)"""
    if not username or len(username) < 3:
        return False, "Username must be at least 3 characters."
    if not password or len(password) < 6:
        return False, "Password must be at least 6 characters."
    if get_user_by_username(username):
        return False, "Username already exists."
    result = create_user(username, password, role="user")
    if result["success"]:
        return True, "Account created successfully."
    return False, str(result["error"])


def get_current_user():
    return session.get("user")


def is_logged_in():
    return "user" in session


def get_all_users() -> list:
    try:
        result = supabase_admin.table("users") \
            .select("id, username, role, created_at, last_login") \
            .execute()
        return result.data
    except Exception as e:
        print(f"Error fetching users: {e}")
        return []


def get_user_by_username(username: str):
    try:
        result = supabase_admin.table("users") \
            .select("*") \
            .eq("username", username) \
            .execute()
        return result.data[0] if result.data else None
    except Exception as e:
        print(f"Error fetching user: {e}")
        return None


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not is_logged_in():
            return jsonify({"error": "Login required."}), 401
        return f(*args, **kwargs)
    return decorated


def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        user = get_current_user()
        if not user:
            return jsonify({"error": "Login required."}), 401
        if user.get("role") != "admin":
            return jsonify({"error": "Admin access required."}), 403
        return f(*args, **kwargs)
    return decorated


if __name__ == "__main__":
    seed_default_admin()
