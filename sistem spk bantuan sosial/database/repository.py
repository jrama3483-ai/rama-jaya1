"""Akses data (query) terpusat agar route tetap ringkas."""
import json

from database.db import get_db
from rules.criteria import CRITERIA
from rules.hard_rules import HARD_RULE_DEFS, parse_value
from services.utils import now

CAND_FIELDS = ["nik", "nama", "wilayah", "umur", "pekerjaan", "status_kawin", "desil",
               "kondisi_rumah", "tanggungan", "pendapatan", "pendidikan", "disabilitas", "aset"]


# ---------------------------------------------------------------- users
def get_user_by_login(login):
    return get_db().execute(
        "SELECT * FROM users WHERE lower(username)=lower(?) OR lower(email)=lower(?)",
        (login, login)).fetchone()


def get_user(uid):
    return get_db().execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()


# ----------------------------------------------------------- candidates
def list_candidates():
    return get_db().execute("SELECT * FROM candidates ORDER BY id").fetchall()


def get_candidate(cid):
    return get_db().execute("SELECT * FROM candidates WHERE id=?", (cid,)).fetchone()


def get_candidate_by_nik(nik):
    return get_db().execute("SELECT * FROM candidates WHERE nik=?", (nik,)).fetchone()


def count_candidates():
    return get_db().execute("SELECT COUNT(*) FROM candidates").fetchone()[0]


def insert_candidate(clean):
    db = get_db()
    ts = now()
    cols = CAND_FIELDS + ["created_at", "updated_at"]
    vals = [clean[f] for f in CAND_FIELDS] + [ts, ts]
    cur = db.execute(
        f"INSERT INTO candidates ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})", vals)
    db.commit()
    return cur.lastrowid


def update_candidate(cid, clean):
    db = get_db()
    sets = ", ".join(f"{f}=?" for f in CAND_FIELDS) + ", updated_at=?"
    db.execute(f"UPDATE candidates SET {sets} WHERE id=?",
               [clean[f] for f in CAND_FIELDS] + [now(), cid])
    db.commit()


def delete_candidate(cid):
    db = get_db()
    db.execute("DELETE FROM candidates WHERE id=?", (cid,))
    db.commit()


def list_wilayah():
    rows = get_db().execute(
        "SELECT wilayah, COUNT(*) n FROM candidates GROUP BY wilayah ORDER BY wilayah").fetchall()
    return [(r["wilayah"], r["n"]) for r in rows]


# ------------------------------------------------------------- settings
def get_setting(key, default=None):
    row = get_db().execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return json.loads(row["value"]) if row else default


def set_setting(key, value):
    db = get_db()
    db.execute("INSERT INTO settings(key,value) VALUES(?,?) "
               "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, json.dumps(value)))
    db.commit()


# ------------------------------------------------------------- criteria
def get_criteria():
    """Kriteria + bobot + sifat dari database, urut sesuai definisi."""
    rows = {r["key"]: r for r in get_db().execute("SELECT * FROM criteria_config")}
    out = []
    for c in CRITERIA:
        r = rows.get(c["key"])
        out.append({**c, "weight": r["weight"] if r else c["weight"],
                    "type": r["type"] if r else c["type"]})
    return out


def save_criteria(weights, types):
    db = get_db()
    for key, w in weights.items():
        db.execute("INSERT INTO criteria_config(key,weight,type) VALUES(?,?,?) "
                   "ON CONFLICT(key) DO UPDATE SET weight=excluded.weight, type=excluded.type",
                   (key, w, types[key]))
    db.commit()


# ----------------------------------------------------------- hard rules
def get_hard_rules():
    """Return dict key -> {def..., enabled, raw, value(ter-parse)}."""
    rows = {r["key"]: r for r in get_db().execute("SELECT * FROM hard_rules")}
    out = {}
    for d in HARD_RULE_DEFS:
        r = rows.get(d["key"])
        enabled = bool(r["enabled"]) if r else d["enabled"]
        raw = r["value"] if r else d["default"]
        out[d["key"]] = {**d, "enabled": enabled, "raw": raw,
                         "value": parse_value(d["kind"], raw)}
    return out


def save_hard_rules(items):
    """items: {key: (enabled: bool, raw_value: str)}"""
    db = get_db()
    for key, (enabled, raw) in items.items():
        db.execute("INSERT INTO hard_rules(key,enabled,value) VALUES(?,?,?) "
                   "ON CONFLICT(key) DO UPDATE SET enabled=excluded.enabled, value=excluded.value",
                   (key, 1 if enabled else 0, raw))
    db.commit()


# ----------------------------------------------------------------- runs
def create_run(info, results):
    db = get_db()
    cur = db.execute(
        "INSERT INTO runs(created_at,user_name,method,quota_mode,quota_total,total,passed,failed,"
        "recommended,reserve,config_json,note) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
        (now(), info["user_name"], info["method"], info["quota_mode"], info["quota_total"],
         info["total"], info["passed"], info["failed"], info["recommended"], info["reserve"],
         json.dumps(info["config"]), info.get("note", "")))
    run_id = cur.lastrowid
    db.executemany(
        "INSERT INTO results(run_id,candidate_id,nik,nama,wilayah,desil,pendapatan,rank,score,"
        "status,reasons) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
        [(run_id, r["candidate_id"], r["nik"], r["nama"], r["wilayah"], r["desil"],
          r["pendapatan"], r["rank"], r["score"], r["status"], r["reasons"]) for r in results])
    db.commit()
    return run_id


def get_run(run_id):
    return get_db().execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()


def get_latest_run():
    return get_db().execute("SELECT * FROM runs ORDER BY id DESC LIMIT 1").fetchone()


def list_runs(limit=None):
    sql = "SELECT * FROM runs ORDER BY id DESC"
    if limit:
        sql += f" LIMIT {int(limit)}"
    return get_db().execute(sql).fetchall()


def get_results(run_id):
    return get_db().execute(
        "SELECT * FROM results WHERE run_id=? ORDER BY (rank IS NULL), rank, nama",
        (run_id,)).fetchall()


def data_changed_since(run):
    """True bila data calon berubah (tambah/ubah/hapus) setelah perhitungan ``run``."""
    if not run:
        return False
    db = get_db()
    if count_candidates() != run["total"]:
        return True
    return db.execute("SELECT 1 FROM candidates WHERE updated_at > ? LIMIT 1",
                      (run["created_at"],)).fetchone() is not None
