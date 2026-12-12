"""Hard rule (syarat mutlak) kelayakan penerima bansos.

Setiap aturan memiliki definisi default di ``HARD_RULE_DEFS``; nilai ambang
dan status aktif disimpan di database sehingga bisa diubah dari menu
Konfigurasi. ``evaluate`` mengembalikan daftar *alasan spesifik* kegagalan
agar keputusan transparan dan dapat diaudit.
"""
from rules.criteria import OPTIONS
from services.utils import rupiah

HARD_RULE_DEFS = [
    dict(key="max_pendapatan", label="Batas maksimum pendapatan bulanan",
         description="Gugur jika pendapatan per bulan melebihi ambang (Rp).",
         kind="number", unit="Rp", default="2500000", enabled=True),
    dict(key="max_desil", label="Batas maksimum desil",
         description="Gugur jika desil lebih besar dari nilai ini (mis. 4 = hanya desil 1-4).",
         kind="number", unit="desil", default="4", enabled=True),
    dict(key="aset_terlarang", label="Aset terlarang",
         description="Gugur jika memiliki salah satu aset bernilai tinggi berikut.",
         kind="list", options=OPTIONS["aset"], default="Mobil,Tanah Luas", enabled=True),
    dict(key="pekerjaan_terlarang", label="Pekerjaan terlarang",
         description="Gugur jika bekerja pada profesi berpenghasilan tetap negara berikut.",
         kind="list", options=OPTIONS["pekerjaan"], default="PNS/TNI/Polri", enabled=True),
    dict(key="min_umur", label="Batas minimum umur",
         description="Gugur jika umur kurang dari nilai ini (relevan untuk bantuan tertentu).",
         kind="number", unit="tahun", default="17", enabled=False),
    dict(key="max_umur", label="Batas maksimum umur",
         description="Gugur jika umur lebih dari nilai ini.",
         kind="number", unit="tahun", default="80", enabled=False),
]
RULE_DEF_MAP = {r["key"]: r for r in HARD_RULE_DEFS}


def parse_value(kind, raw):
    """Ubah nilai teks dari database menjadi tipe Python sesuai jenis aturan."""
    if kind == "number":
        return float(raw)
    return [x.strip() for x in str(raw).split(",") if x.strip()]


def evaluate(c, rules):
    """Evaluasi satu calon terhadap seluruh hard rule aktif.

    ``rules``: dict key -> {"enabled": bool, "value": nilai_ter-parse}.
    Mengembalikan list alasan (kosong = lolos hard rule).
    """
    reasons = []

    def on(key):
        return key in rules and rules[key]["enabled"]

    if on("max_pendapatan") and c["pendapatan"] > rules["max_pendapatan"]["value"]:
        reasons.append(
            f"Pendapatan {rupiah(c['pendapatan'])} melebihi batas {rupiah(rules['max_pendapatan']['value'])}")
    if on("max_desil") and c["desil"] > rules["max_desil"]["value"]:
        reasons.append(f"Desil {c['desil']} melebihi batas desil {int(rules['max_desil']['value'])}")
    if on("aset_terlarang") and c["aset"] in rules["aset_terlarang"]["value"]:
        reasons.append(f"Memiliki aset terlarang: {c['aset']}")
    if on("pekerjaan_terlarang") and c["pekerjaan"] in rules["pekerjaan_terlarang"]["value"]:
        reasons.append(f"Pekerjaan tidak memenuhi syarat: {c['pekerjaan']}")
    if on("min_umur") and c["umur"] < rules["min_umur"]["value"]:
        reasons.append(f"Umur {c['umur']} di bawah batas minimum {int(rules['min_umur']['value'])}")
    if on("max_umur") and c["umur"] > rules["max_umur"]["value"]:
        reasons.append(f"Umur {c['umur']} melebihi batas maksimum {int(rules['max_umur']['value'])}")
    return reasons
