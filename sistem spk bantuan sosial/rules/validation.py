"""Validasi & normalisasi input data calon penerima (form maupun impor file)."""
import re

from rules.criteria import OPTIONS


def _norm(s):
    return re.sub(r"\s+", " ", str(s)).strip().lower()


def _match_option(value, options):
    """Cocokkan nilai (tanpa peduli huruf besar/kecil) ke daftar opsi baku."""
    v = _norm(value)
    for o in options:
        if _norm(o) == v:
            return o
    return None


def _to_int(value, minimum, maximum, label, errors, key):
    if value is None or str(value).strip() == "":
        errors[key] = f"{label} wajib diisi."
        return None
    s = str(value).strip()
    s = re.sub(r"(?i)^rp\.?\s*", "", s).replace(" ", "")
    if re.fullmatch(r"\d{1,3}(\.\d{3})+(,\d+)?", s):      # 1.500.000
        s = s.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(,\d{3})+(\.\d+)?", s):    # 1,500,000
        s = s.replace(",", "")
    try:
        f = float(s)
    except ValueError:
        errors[key] = f"{label} harus berupa angka."
        return None
    if f != int(f):
        errors[key] = f"{label} harus bilangan bulat."
        return None
    n = int(f)
    if n < minimum or (maximum is not None and n > maximum):
        rng = f"antara {minimum} dan {maximum}" if maximum is not None else f"minimal {minimum}"
        errors[key] = f"{label} harus {rng}."
        return None
    return n


def validate_candidate(data):
    """Validasi satu baris data. Return (clean_dict, errors_dict)."""
    errors, clean = {}, {}

    nik_raw = str(data.get("nik", "") or "").strip()
    if re.fullmatch(r"\d+\.0", nik_raw):      # NIK terbaca sebagai float dari Excel
        nik_raw = nik_raw[:-2]
    nik = re.sub(r"\D", "", nik_raw)
    if not nik:
        errors["nik"] = "NIK wajib diisi."
    elif len(nik) != 16:
        errors["nik"] = "NIK harus tepat 16 digit angka."
    clean["nik"] = nik

    nama = re.sub(r"\s+", " ", str(data.get("nama", "") or "")).strip()
    if not nama:
        errors["nama"] = "Nama wajib diisi."
    elif len(nama) > 100:
        errors["nama"] = "Nama maksimal 100 karakter."
    clean["nama"] = nama

    wilayah = re.sub(r"\s+", " ", str(data.get("wilayah", "") or "")).strip()
    if not wilayah:
        errors["wilayah"] = "Wilayah wajib diisi."
    clean["wilayah"] = wilayah

    clean["umur"] = _to_int(data.get("umur"), 0, 120, "Umur", errors, "umur")
    clean["desil"] = _to_int(data.get("desil"), 1, 10, "Desil", errors, "desil")
    clean["tanggungan"] = _to_int(data.get("tanggungan"), 0, 30, "Jumlah tanggungan", errors, "tanggungan")
    clean["pendapatan"] = _to_int(data.get("pendapatan"), 0, None, "Pendapatan", errors, "pendapatan")

    labels = {
        "pekerjaan": "Pekerjaan", "status_kawin": "Status perkawinan",
        "kondisi_rumah": "Kondisi rumah", "pendidikan": "Pendidikan",
        "disabilitas": "Disabilitas", "aset": "Aset",
    }
    for key, label in labels.items():
        raw = data.get(key)
        if raw is None or str(raw).strip() == "":
            errors[key] = f"{label} wajib diisi."
            clean[key] = None
            continue
        m = _match_option(raw, OPTIONS[key])
        if m is None:
            errors[key] = f"{label} '{raw}' tidak dikenal. Pilihan: {', '.join(OPTIONS[key])}."
        clean[key] = m
    return clean, errors
