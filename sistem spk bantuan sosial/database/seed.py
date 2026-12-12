"""Seed data awal: akun admin, konfigurasi default, dan data contoh calon penerima.

Semua data calon penerima adalah DATA FIKTIF (NIK & nama acak) untuk demo.
"""
import json
import random

from werkzeug.security import generate_password_hash

from rules.criteria import CRITERIA, OPTIONS
from rules.hard_rules import HARD_RULE_DEFS
from services.utils import now
from spk_methods import ahp

NAMA_DEPAN = ["Budi", "Siti", "Agus", "Dewi", "Slamet", "Sri", "Joko", "Rina", "Ahmad", "Wati",
              "Hendra", "Lestari", "Bambang", "Yuni", "Eko", "Fitri", "Rudi", "Nur", "Dedi", "Ani",
              "Wahyu", "Tini", "Supri", "Mariam", "Imam", "Endang", "Yanto", "Ratna", "Darto", "Sumiati"]
NAMA_BELAKANG = ["Santoso", "Rahayu", "Wijaya", "Lestari", "Pratama", "Hidayat", "Susanti", "Saputra",
                 "Kusuma", "Wulandari", "Nugroho", "Handayani", "Setiawan", "Purnomo", "Utami",
                 "Hartono", "Astuti", "Prasetyo", "Maulana", "Siregar"]
WILAYAH = ["Desa Sukamaju", "Desa Mekar Jaya", "Kelurahan Sidorejo", "Desa Harapan"]

DEFAULT_ADMIN = dict(username="admin", email="admin@bansos.local",
                     full_name="Administrator Program", password="admin123")


def _make_candidates(n=60, seed=42):
    rnd = random.Random(seed)
    rows, used = [], set()
    for i in range(n):
        desil = rnd.choices(range(1, 11), weights=[10, 14, 14, 14, 10, 8, 6, 4, 3, 2])[0]
        base = 400_000 + (desil - 1) * 420_000
        pendapatan = int(max(0, rnd.gauss(base, base * 0.25)) // 10_000 * 10_000)
        umur = rnd.randint(19, 78)
        pekerjaan = rnd.choices(
            OPTIONS["pekerjaan"], weights=[22, 24, 16, 14, 10, 8, 2] if desil <= 5 else [4, 8, 10, 14, 22, 28, 14])[0]
        poor = desil <= 4
        kondisi = rnd.choices(OPTIONS["kondisi_rumah"],
                              weights=[25, 30, 25, 15, 5] if poor else [2, 8, 20, 40, 30])[0]
        aset = rnd.choices(OPTIONS["aset"],
                           weights=[40, 28, 18, 6, 5, 3] if poor else [10, 25, 15, 15, 15, 20])[0]
        pendidikan = rnd.choices(OPTIONS["pendidikan"],
                                 weights=[14, 38, 26, 17, 5] if poor else [3, 15, 25, 35, 22])[0]
        disab = rnd.choices(OPTIONS["disabilitas"], weights=[84, 8, 5, 3])[0]
        while True:
            nik = "3201" + "".join(str(rnd.randint(0, 9)) for _ in range(12))
            if nik not in used:
                used.add(nik)
                break
        rows.append(dict(
            nik=nik, nama=f"{rnd.choice(NAMA_DEPAN)} {rnd.choice(NAMA_BELAKANG)}",
            wilayah=WILAYAH[i % len(WILAYAH)], umur=umur, pekerjaan=pekerjaan,
            status_kawin=rnd.choices(OPTIONS["status_kawin"], weights=[10, 62, 12, 16])[0],
            desil=desil, kondisi_rumah=kondisi, tanggungan=rnd.choices(range(0, 8), weights=[6, 14, 22, 24, 18, 10, 4, 2])[0],
            pendapatan=pendapatan, pendidikan=pendidikan, disabilitas=disab, aset=aset))
    return rows


def seed_if_empty(db, config):
    ts = now()
    if db.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        a = DEFAULT_ADMIN
        db.execute("INSERT INTO users(username,email,full_name,password_hash,role,created_at) "
                   "VALUES(?,?,?,?,?,?)",
                   (a["username"], a["email"], a["full_name"],
                    generate_password_hash(a["password"]), "admin", ts))

    if db.execute("SELECT COUNT(*) FROM criteria_config").fetchone()[0] == 0:
        db.executemany("INSERT INTO criteria_config(key,weight,type) VALUES(?,?,?)",
                       [(c["key"], c["weight"], c["type"]) for c in CRITERIA])

    if db.execute("SELECT COUNT(*) FROM hard_rules").fetchone()[0] == 0:
        db.executemany("INSERT INTO hard_rules(key,enabled,value) VALUES(?,?,?)",
                       [(r["key"], 1 if r["enabled"] else 0, r["default"]) for r in HARD_RULE_DEFS])

    if db.execute("SELECT COUNT(*) FROM settings").fetchone()[0] == 0:
        defaults = {
            "method": "SAW",
            "periode": config.get("DEFAULT_PERIODE", "Periode 2026"),
            "quota_mode": "global",
            "quota_total": 20,
            "quota_wilayah": {w: 5 for w in WILAYAH},
            "ahp_matrix": ahp.default_matrix_from_weights([c["weight"] for c in CRITERIA]),
        }
        db.executemany("INSERT INTO settings(key,value) VALUES(?,?)",
                       [(k, json.dumps(v)) for k, v in defaults.items()])

    if db.execute("SELECT COUNT(*) FROM candidates").fetchone()[0] == 0:
        cols = ["nik", "nama", "wilayah", "umur", "pekerjaan", "status_kawin", "desil",
                "kondisi_rumah", "tanggungan", "pendapatan", "pendidikan", "disabilitas", "aset"]
        db.executemany(
            f"INSERT INTO candidates({','.join(cols)},created_at,updated_at) "
            f"VALUES({','.join('?' * (len(cols) + 2))})",
            [[r[c] for c in cols] + [ts, ts] for r in _make_candidates()])
    db.commit()
