"""Definisi 10 kriteria kelayakan, nilai kategorikal, dan konversi ke skor.

Konvensi skor: untuk kriteria kategorikal, skor 1-5 dimana **semakin tinggi
= semakin membutuhkan/rentan**. Kriteria numerik mentah (desil, tanggungan,
pendapatan) dipakai apa adanya, sehingga sifat Benefit/Cost memiliki arti
yang nyata:
  * Desil       -> Cost    (desil kecil = lebih miskin = lebih diprioritaskan)
  * Pendapatan  -> Cost    (pendapatan kecil lebih diprioritaskan)
  * Tanggungan  -> Benefit (tanggungan banyak lebih diprioritaskan)
  * Lainnya     -> Benefit (skor kerentanan 1-5)
"""
from collections import OrderedDict

PEKERJAAN_SKOR = OrderedDict([
    ("Tidak Bekerja", 5),
    ("Buruh Harian Lepas", 4),
    ("Petani/Nelayan", 3),
    ("Pedagang Kecil", 3),
    ("Wiraswasta", 2),
    ("Karyawan Swasta", 2),
    ("PNS/TNI/Polri", 1),
])
STATUS_SKOR = OrderedDict([
    ("Belum Menikah", 2),
    ("Menikah", 3),
    ("Cerai Hidup", 4),
    ("Cerai Mati", 5),
])
KONDISI_RUMAH_SKOR = OrderedDict([
    ("Rusak Berat", 5),
    ("Rusak Sedang", 4),
    ("Rusak Ringan", 3),
    ("Layak Huni", 2),
    ("Permanen Baik", 1),
])
PENDIDIKAN_SKOR = OrderedDict([
    ("Tidak Sekolah", 5),
    ("SD", 4),
    ("SMP", 3),
    ("SMA/SMK", 2),
    ("Diploma/Sarjana", 1),
])
DISABILITAS_SKOR = OrderedDict([
    ("Tidak Ada", 1),
    ("Ringan", 3),
    ("Sedang", 4),
    ("Berat", 5),
])
ASET_SKOR = OrderedDict([
    ("Tidak Ada", 5),
    ("Sepeda Motor", 3),
    ("Ternak/Kebun Kecil", 3),
    ("Usaha Produktif", 2),
    ("Tanah Luas", 1),
    ("Mobil", 1),
])

# Daftar pilihan untuk form / validasi / impor
OPTIONS = {
    "pekerjaan": list(PEKERJAAN_SKOR),
    "status_kawin": list(STATUS_SKOR),
    "kondisi_rumah": list(KONDISI_RUMAH_SKOR),
    "pendidikan": list(PENDIDIKAN_SKOR),
    "disabilitas": list(DISABILITAS_SKOR),
    "aset": list(ASET_SKOR),
}


def skor_umur(umur):
    """Konversi umur -> skor kerentanan 1-5 (lansia lebih rentan)."""
    if umur >= 60:
        return 5
    if umur >= 50:
        return 4
    if umur >= 40:
        return 3
    if umur >= 25:
        return 2
    return 1


# Urutan tetap 10 kriteria (dipakai juga sebagai urutan baris/kolom matriks AHP)
CRITERIA = [
    dict(key="umur", label="Umur", weight=0.05, type="benefit",
         note="Skor 1-5 berdasarkan kelompok umur (lansia lebih rentan)"),
    dict(key="pekerjaan", label="Pekerjaan", weight=0.10, type="benefit",
         note="Skor 1-5; tidak bekerja = 5, PNS/TNI/Polri = 1"),
    dict(key="status_kawin", label="Status Perkawinan", weight=0.05, type="benefit",
         note="Skor 1-5; cerai mati = 5, belum menikah = 2"),
    dict(key="desil", label="Desil", weight=0.20, type="cost",
         note="Nilai mentah 1-10; makin kecil makin diprioritaskan"),
    dict(key="kondisi_rumah", label="Kondisi Rumah", weight=0.12, type="benefit",
         note="Skor 1-5; rusak berat = 5"),
    dict(key="tanggungan", label="Jumlah Tanggungan", weight=0.10, type="benefit",
         note="Nilai mentah; makin banyak makin diprioritaskan"),
    dict(key="pendapatan", label="Pendapatan", weight=0.18, type="cost",
         note="Nilai mentah (Rp/bulan); makin kecil makin diprioritaskan"),
    dict(key="pendidikan", label="Pendidikan", weight=0.05, type="benefit",
         note="Skor 1-5; tidak sekolah = 5"),
    dict(key="disabilitas", label="Disabilitas", weight=0.08, type="benefit",
         note="Skor 1-5; disabilitas berat = 5"),
    dict(key="aset", label="Aset", weight=0.07, type="benefit",
         note="Skor 1-5; tanpa aset = 5, aset bernilai tinggi = 1"),
]
CRITERIA_KEYS = [c["key"] for c in CRITERIA]


def criteria_vector(c):
    """Ubah satu baris calon penerima menjadi vektor nilai 10 kriteria."""
    return [
        float(skor_umur(c["umur"])),
        float(PEKERJAAN_SKOR[c["pekerjaan"]]),
        float(STATUS_SKOR[c["status_kawin"]]),
        float(c["desil"]),
        float(KONDISI_RUMAH_SKOR[c["kondisi_rumah"]]),
        float(c["tanggungan"]),
        float(c["pendapatan"]),
        float(PENDIDIKAN_SKOR[c["pendidikan"]]),
        float(DISABILITAS_SKOR[c["disabilitas"]]),
        float(ASET_SKOR[c["aset"]]),
    ]


REQUIRED_FIELDS = [
    "nik", "nama", "wilayah", "umur", "pekerjaan", "status_kawin", "desil",
    "kondisi_rumah", "tanggungan", "pendapatan", "pendidikan", "disabilitas", "aset",
]


def check_completeness(c):
    """Kembalikan daftar field yang kosong / tidak valid pada satu calon."""
    missing = []
    for f in REQUIRED_FIELDS:
        v = c[f] if f in c.keys() else None
        if v is None or (isinstance(v, str) and not v.strip()):
            missing.append(f)
    maps = {
        "pekerjaan": PEKERJAAN_SKOR, "status_kawin": STATUS_SKOR,
        "kondisi_rumah": KONDISI_RUMAH_SKOR, "pendidikan": PENDIDIKAN_SKOR,
        "disabilitas": DISABILITAS_SKOR, "aset": ASET_SKOR,
    }
    for f, m in maps.items():
        if f not in missing and c[f] not in m:
            missing.append(f)
    return missing
