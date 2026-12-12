"""Konfigurasi aplikasi SPK Bansos.

Semua nilai dapat di-override lewat environment variable sehingga mudah
dipindahkan ke server produksi tanpa mengubah kode.
"""
import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


class Config:
    APP_NAME = "SPK Bansos"
    APP_SUBTITLE = "Sistem Pendukung Keputusan Seleksi Penerima Bantuan Sosial"
    DEFAULT_PERIODE = "Periode 2026 - Tahap I"

    # PENTING: ganti SECRET_KEY di produksi (export SECRET_KEY="...acak panjang...")
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-ganti-kunci-rahasia-ini-di-produksi")
    DATABASE = os.environ.get(
        "DATABASE_PATH", os.path.join(BASE_DIR, "instance", "spk_bansos.db")
    )

    # Keamanan session / cookie
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("COOKIE_SECURE", "0") == "1"
    PERMANENT_SESSION_LIFETIME = 60 * 60 * 8  # 8 jam

    MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # batas upload 5 MB

    # Pembatasan percobaan login gagal (per IP)
    LOGIN_MAX_ATTEMPTS = 5
    LOGIN_LOCK_SECONDS = 300
