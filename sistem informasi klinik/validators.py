import re
from datetime import date, datetime

class ValidationError(Exception): pass
class AllergyWarning(ValidationError): pass

PHONE = re.compile(r"^(\+62|62|0)8\d{7,11}$")

def required(v, label):
    v = (v or "").strip()
    if not v: raise ValidationError(f"{label} wajib diisi.")
    return v

def phone(v):
    v = required(v, "Nomor telepon").replace(" ", "").replace("-", "")
    if not PHONE.match(v): raise ValidationError("Format nomor telepon tidak valid (contoh 081234567890).")
    return v

def past_date(v, label="Tanggal lahir"):
    v = required(v, label)
    try: d = datetime.strptime(v, "%Y-%m-%d").date()
    except ValueError: raise ValidationError(f"Format {label.lower()} harus YYYY-MM-DD.")
    if d > date.today(): raise ValidationError(f"{label} tidak boleh di masa depan.")
    return v

def number(v, label, integer=False):
    try: n = float(v)
    except (TypeError, ValueError): raise ValidationError(f"{label} harus berupa angka.")
    if n < 0: raise ValidationError(f"{label} tidak boleh negatif.")
    return int(n) if integer else n
