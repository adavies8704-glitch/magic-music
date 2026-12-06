import os
import random
import sqlite3
from datetime import datetime, timedelta, timezone

from flask import Flask, jsonify, request

import licensing

DB_PATH = os.environ.get("DB_PATH", "codes.db")
ADMIN_TOKEN = os.environ.get("ADMIN_TOKEN", "")
PLAN_DAYS = int(os.environ.get("PLAN_DAYS", "30"))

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
            "machine_id TEXT, used_at TEXT, expires_at TEXT)"
        )
        conn.commit()


def now() -> datetime:
    return datetime.now(timezone.utc)


def parse(ts: str):
    if not ts:
        return None
    try:
        d = datetime.fromisoformat(ts)
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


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
                "INSERT INTO codes (serial, used, machine_id, used_at, expires_at) "
                "VALUES (?,0,NULL,NULL,NULL)",
                (serial,),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM codes WHERE serial=?", (serial,)).fetchone()

        if row["used"] and row["machine_id"] != machine_id:
            return jsonify(ok=False, reason="used_other_device"), 409

        exp = parse(row["expires_at"])
        if row["used"] and exp and now() >= exp:
            return jsonify(ok=False, reason="expired", expires_at=row["expires_at"]), 403

        if not row["used"]:
            expires = (now() + timedelta(days=PLAN_DAYS)).isoformat()
            conn.execute(
                "UPDATE codes SET used=1, machine_id=?, used_at=?, expires_at=? WHERE serial=?",
                (machine_id, now().isoformat(), expires, serial),
            )
            conn.commit()
            return jsonify(ok=True, expires_at=expires)

        return jsonify(ok=True, already=True, expires_at=row["expires_at"])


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


@app.get("/admin/list")
def admin_list():
    if not ADMIN_TOKEN or request.headers.get("X-Admin-Token") != ADMIN_TOKEN:
        return jsonify(ok=False, reason="forbidden"), 403
    with db() as conn:
        rows = conn.execute(
            "SELECT serial, used, machine_id, used_at, expires_at FROM codes ORDER BY used_at"
        ).fetchall()
    return jsonify(ok=True, codes=[dict(r) for r in rows])


@app.post("/admin/extend")
def admin_extend():
    if not ADMIN_TOKEN or request.headers.get("X-Admin-Token") != ADMIN_TOKEN:
        return jsonify(ok=False, reason="forbidden"), 403
    d = request.get_json(silent=True) or {}
    serial = (d.get("serial") or "").strip()
    days = int(d.get("days", PLAN_DAYS))
    with db() as conn:
        row = conn.execute("SELECT expires_at FROM codes WHERE serial=?", (serial,)).fetchone()
        if not row:
            return jsonify(ok=False, reason="no_such_code"), 404
        base = parse(row["expires_at"]) or now()
        if base < now():
            base = now()
        new_exp = (base + timedelta(days=days)).isoformat()
        conn.execute("UPDATE codes SET expires_at=? WHERE serial=?", (new_exp, serial))
        conn.commit()
    return jsonify(ok=True, expires_at=new_exp)


ADMIN_PAGE = """<!doctype html><html><head><meta charset=utf-8>
<title>Magic Music Admin</title><style>
body{font-family:system-ui;margin:24px;background:#05070E;color:#E8E8E8}
input,button{padding:8px;border-radius:8px;border:1px solid #00A0FF;background:#0E1524;color:#E8E8E8}
button{background:linear-gradient(90deg,#F4E08A,#D4AF37);color:#1A1400;border:0;font-weight:700;cursor:pointer}
.row{padding:8px;border-bottom:1px solid #123}
.g{color:#39E58C}.r{color:#FF5A5A}</style></head><body>
<h2>Magic Music — Subscriptions</h2>
<div>Admin token: <input id=tok type=password size=30> <button onclick=load()>Load</button></div>
<div id=list></div>
<script>
async function load(){
 const tok=document.getElementById('tok').value;
 const r=await fetch('/admin/list',{headers:{'X-Admin-Token':tok}});
 const j=await r.json(); const el=document.getElementById('list'); el.innerHTML='';
 if(!j.ok){el.textContent='Error: '+j.reason;return;}
 const now=Date.now();
 for(const c of j.codes){
  const exp=c.expires_at?Date.parse(c.expires_at):0;
  const active=c.used&&exp>now;
  const d=document.createElement('div'); d.className='row';
  const st=active?'<span class=g>ACTIVE</span>':(c.used?'<span class=r>EXPIRED</span>':'pending');
  d.innerHTML=c.serial+' — '+st+' — exp: '+(c.expires_at||'-');
  const b=document.createElement('button'); b.textContent='+30 days';
  b.onclick=async()=>{await fetch('/admin/extend',{method:'POST',headers:{'Content-Type':'application/json','X-Admin-Token':tok}},body:JSON.stringify({serial:c.serial,days:30})});load();};
  d.appendChild(b); el.appendChild(d);
 }
}
</script></body></html>"""


@app.get("/admin")
def admin_page():
    return ADMIN_PAGE


init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))