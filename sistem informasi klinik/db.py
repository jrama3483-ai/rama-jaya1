"""Lapisan data. Ganti isi q/one/run untuk beralih ke PostgreSQL / REST API; modul lain tidak berubah."""
import os, sqlite3
from werkzeug.security import generate_password_hash as ph
from flask import g

DB = os.environ.get("CLINIC_DB", "clinic.db")
SCHEMA = """
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT NOT NULL, username TEXT UNIQUE NOT NULL, pw TEXT NOT NULL, role TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS patients(id INTEGER PRIMARY KEY, name TEXT NOT NULL, phone TEXT NOT NULL, dob TEXT NOT NULL, allergies TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS doctors(id INTEGER PRIMARY KEY, name TEXT NOT NULL, specialty TEXT, schedule TEXT);
CREATE TABLE IF NOT EXISTS services(id INTEGER PRIMARY KEY, name TEXT NOT NULL, price REAL NOT NULL CHECK(price>=0));
CREATE TABLE IF NOT EXISTS drugs(id INTEGER PRIMARY KEY, name TEXT NOT NULL, klass TEXT DEFAULT '', stock INTEGER NOT NULL CHECK(stock>=0), price REAL NOT NULL CHECK(price>=0));
CREATE TABLE IF NOT EXISTS visits(id INTEGER PRIMARY KEY, patient_id INTEGER NOT NULL REFERENCES patients(id), doctor_id INTEGER NOT NULL REFERENCES doctors(id),
  date TEXT NOT NULL, queue_no INTEGER, status TEXT NOT NULL DEFAULT 'Menunggu', diagnosis TEXT DEFAULT '', notes TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS visit_items(id INTEGER PRIMARY KEY, visit_id INTEGER NOT NULL REFERENCES visits(id), kind TEXT NOT NULL, ref_id INTEGER, name TEXT, qty INTEGER, price REAL);
CREATE TABLE IF NOT EXISTS invoices(id INTEGER PRIMARY KEY, visit_id INTEGER UNIQUE NOT NULL REFERENCES visits(id), total REAL, status TEXT DEFAULT 'Belum Bayar', method TEXT, paid_at TEXT, created_at TEXT);
"""

def conn():
    if "db" not in g:
        g.db = sqlite3.connect(DB); g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys=ON")
    return g.db

def close(_=None):
    d = g.pop("db", None)
    if d: d.close()

def q(sql, a=()): return conn().execute(sql, a).fetchall()
def one(sql, a=()): r = q(sql, a); return r[0] if r else None
def run(sql, a=()):
    c = conn(); cur = c.execute(sql, a); c.commit(); return cur.lastrowid

def init():
    c = sqlite3.connect(DB); c.executescript(SCHEMA)
    if not c.execute("SELECT 1 FROM doctors").fetchone():
        c.executemany("INSERT INTO doctors(name,specialty,schedule) VALUES(?,?,?)",
            [("dr. Ayu Lestari","Umum","Sen-Jum 08:00-14:00"),("drg. Budi Santoso","Gigi","Sen-Kam 13:00-19:00")])
        c.executemany("INSERT INTO services(name,price) VALUES(?,?)",
            [("Konsultasi",50000),("Cabut Gigi",150000),("Jahit Luka",120000)])
        c.executemany("INSERT INTO drugs(name,klass,stock,price) VALUES(?,?,?,?)",
            [("Paracetamol 500mg","analgesik",100,3000),("Amoxicillin 500mg","penisilin",50,5000),
             ("Ibuprofen 400mg","nsaid",20,4000),("Cetirizine 10mg","antihistamin",8,2500)])
        c.executemany("INSERT INTO patients(name,phone,dob,allergies) VALUES(?,?,?,?)",
            [("Siti Rahma","081234567890","1990-05-12","penisilin"),("Andi Pratama","085212345678","1985-11-02","")])
    if not c.execute("SELECT 1 FROM users").fetchone():
        c.executemany("INSERT INTO users(name,username,pw,role) VALUES(?,?,?,?)",
            [("Administrator","admin",ph("admin123"),"admin"),("dr. Ayu Lestari","dokter",ph("dokter123"),"dokter"),
             ("Petugas Pendaftaran","resepsionis",ph("resepsionis123"),"resepsionis")])
    c.commit(); c.close()
