import os
import random
import sqlite3
from datetime import datetime, timezone

from flask import Flask, jsonify, request

import licensing

DB_PATH = os.environ.get("DB_PATH", "codes.db")
ADMIN_TOKEN = os.environ.get("ADMIN_TOKEN", "")

app = Flask(__name__)


def db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with db() as conn:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS codes ("
            "serial TEXT PRIMARY KEY, used INTEGER DEFAULT 0, "
            "machine_id TEXT, used_at TEXT)"
        )
        conn.commit()


@app.get("/health")
def health():
    return jsonify(ok=True)


@app.post("/activate")
def activate():
    data = request.get_json(silent=True) or {}
    code = (data.get("code") or "").strip().upper()
    machine_id = (data.get("machine_id") or "").strip()

    if not licensing.validate(code):
        return jsonify(ok=False, reason="invalid"), 403
    if not machine_id:
        return jsonify(ok=False, reason="missing_machine_id"), 400

    serial = code.split("-")[1]
    with db() as conn:
        row = conn.execute("SELECT * FROM codes WHERE serial=?", (serial,)).fetchone()
        if row is None:
            conn.execute(
                "INSERT INTO codes (serial, used, machine_id, used_at) VALUES (?,0,NULL,NULL)",
                (serial,),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM codes WHERE serial=?", (serial,)).fetchone()

        if row["used"]:
            if row["machine_id"] == machine_id:
                return jsonify(ok=True, already=True)
            return jsonify(ok=False, reason="used_other_device"), 409

        conn.execute(
            "UPDATE codes SET used=1, machine_id=?, used_at=? WHERE serial=?",
            (machine_id, datetime.now(timezone.utc).isoformat(), serial),
        )
        conn.commit()
    return jsonify(ok=True)


@app.post("/admin/generate")
def admin_generate():
    if not ADMIN_TOKEN or request.headers.get("X-Admin-Token") != ADMIN_TOKEN:
        return jsonify(ok=False, reason="forbidden"), 403
    data = request.get_json(silent=True) or {}
    n = int(data.get("count", 1))
    codes = []
    with db() as conn:
        for _ in range(n):
            serial = f"{random.randint(100000, 999999)}"
            while conn.execute("SELECT 1 FROM codes WHERE serial=?", (serial,)).fetchone():
                serial = f"{random.randint(100000, 999999)}"
            conn.execute("INSERT INTO codes (serial) VALUES (?)", (serial,))
            codes.append(licensing.generate(serial))
        conn.commit()
    return jsonify(ok=True, codes=codes)


init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))