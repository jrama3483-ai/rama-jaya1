"""Fungsi bantu bersama untuk seluruh metode SPK.

Konvensi antarmuka tiap metode:
    compute(matrix, weights, types) -> list[float]
  * matrix  : list baris (alternatif) x kolom (kriteria), nilai numerik
  * weights : bobot per kriteria (sudah ternormalisasi, total 1.0)
  * types   : "benefit" / "cost" per kriteria
  * return  : skor akhir per alternatif (makin besar makin baik)
"""


def normalize_weights(weights):
    """Normalisasikan bobot agar total = 1.0."""
    total = sum(weights)
    if total <= 0:
        raise ValueError("Total bobot harus lebih besar dari 0.")
    return [w / total for w in weights]


def columns(matrix):
    """Transpose: kembalikan daftar kolom."""
    return [list(col) for col in zip(*matrix)]


def positive_shift(col):
    """Geser kolom agar semua nilai > 0 (menghindari pembagian nol pada kriteria cost)."""
    mn = min(col)
    if mn > 0:
        return col
    shift = 1 - mn
    return [x + shift for x in col]
