"""Koneksi SQLite dan skema tabel."""
import os
import sqlite3

from flask import current_app, g

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    email TEXT UNIQUE NOT NULL,
    full_name TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'admin',
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS candidates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nik TEXT UNIQUE NOT NULL,
    nama TEXT NOT NULL,
    wilayah TEXT NOT NULL,
    umur INTEGER NOT NULL,
    pekerjaan TEXT NOT NULL,
    status_kawin TEXT NOT NULL,
    desil INTEGER NOT NULL,
    kondisi_rumah TEXT NOT NULL,
    tanggungan INTEGER NOT NULL,
    pendapatan INTEGER NOT NULL,
    pendidikan TEXT NOT NULL,
    disabilitas TEXT NOT NULL,
    aset TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS criteria_config (
    key TEXT PRIMARY KEY,
    weight REAL NOT NULL,
    type TEXT NOT NULL CHECK (type IN ('benefit','cost'))
);
CREATE TABLE IF NOT EXISTS hard_rules (
    key TEXT PRIMARY KEY,
    enabled INTEGER NOT NULL,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    user_name TEXT NOT NULL,
    method TEXT NOT NULL,
    quota_mode TEXT NOT NULL,
    quota_total INTEGER NOT NULL,
    total INTEGER NOT NULL,
    passed INTEGER NOT NULL,
    failed INTEGER NOT NULL,
    recommended INTEGER NOT NULL,
    reserve INTEGER NOT NULL,
    config_json TEXT NOT NULL,
    note TEXT
);
CREATE TABLE IF NOT EXISTS results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    candidate_id INTEGER,
    nik TEXT NOT NULL,
    nama TEXT NOT NULL,
    wilayah TEXT NOT NULL,
    desil INTEGER,
    pendapatan INTEGER,
    rank INTEGER,
    score REAL,
    status TEXT NOT NULL,
    reasons TEXT
);
CREATE INDEX IF NOT EXISTS idx_results_run ON results(run_id);
"""


def get_db():
    """Koneksi per-request (disimpan di ``flask.g``)."""
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(_exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db(app):
    """Buat skema dan isi seed data bila database masih kosong."""
    os.makedirs(os.path.dirname(app.config["DATABASE"]), exist_ok=True)
    with app.app_context():
        db = get_db()
        db.executescript(SCHEMA)
        db.commit()
        from database.seed import seed_if_empty
        seed_if_empty(db, app.config)
