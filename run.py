#!/usr/bin/env python3
"""
run.py — Single-command entry point
Usage:  python run.py
Then open: http://localhost:5000
"""
import sys, os

# Ensure backend is on path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "backend"))

from backend.app import app   # re-export for gunicorn if needed

if __name__ == "__main__":
    # For direct run, call the backend app directly
    import subprocess, pathlib
    backend = pathlib.Path(__file__).parent / "backend" / "app.py"
    subprocess.run([sys.executable, str(backend)], check=True)
