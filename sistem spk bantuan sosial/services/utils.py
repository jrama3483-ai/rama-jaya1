"""Fungsi bantu umum (format angka, waktu)."""
from datetime import datetime


def rupiah(n):
    """Format angka menjadi 'Rp 1.500.000'."""
    try:
        return "Rp " + f"{int(round(float(n))):,}".replace(",", ".")
    except (TypeError, ValueError):
        return "-"


def now():
    """Timestamp lokal server, format ISO sederhana."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")
