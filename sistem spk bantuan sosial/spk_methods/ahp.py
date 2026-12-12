"""AHP - Analytical Hierarchy Process.

Pada aplikasi ini AHP dipakai untuk menurunkan **bobot kriteria** dari
matriks perbandingan berpasangan (skala Saaty 1/9 .. 9), lalu menghitung
*Consistency Ratio* (CR). Bobot hanya sah dipakai bila CR <= 0.1.
Skor alternatif dihitung dengan penjumlahan terbobot atas nilai
ternormalisasi (sintesis prioritas), memakai bobot hasil AHP.
"""
from spk_methods import saw

RI = {1: 0.0, 2: 0.0, 3: 0.58, 4: 0.90, 5: 1.12, 6: 1.24, 7: 1.32, 8: 1.41,
      9: 1.45, 10: 1.49, 11: 1.51, 12: 1.48, 13: 1.56, 14: 1.57, 15: 1.59}
CR_LIMIT = 0.1


def parse_ratio(text):
    """Parse '3', '0.5', atau '1/3' menjadi float. Raise ValueError bila tidak valid."""
    s = str(text).strip().replace(",", ".")
    if "/" in s:
        a, b = s.split("/", 1)
        val = float(a) / float(b)
    else:
        val = float(s)
    if not (1 / 9 - 1e-9 <= val <= 9 + 1e-9):
        raise ValueError("Nilai harus di antara 1/9 dan 9.")
    return val


def build_full_matrix(upper):
    """Dari dict {(i,j): nilai} (i<j) bangun matriks penuh resiprokal n x n."""
    n = max(j for _, j in upper) + 1 if upper else 1
    mat = [[1.0] * n for _ in range(n)]
    for (i, j), v in upper.items():
        mat[i][j] = v
        mat[j][i] = 1.0 / v
    return mat


def default_matrix_from_weights(weights):
    """Matriks awal yang konsisten dari bobot default (rasio terpotong ke 1/9..9)."""
    n = len(weights)
    mat = [[1.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(n):
            mat[i][j] = round(min(9.0, max(1 / 9, weights[i] / weights[j])), 4)
    return mat


def priority_vector(matrix, iterations=200):
    """Vektor prioritas (eigenvector utama) lewat power iteration - Python murni."""
    n = len(matrix)
    vec = [1.0 / n] * n
    for _ in range(iterations):
        nxt = [sum(matrix[i][j] * vec[j] for j in range(n)) for i in range(n)]
        s = sum(nxt)
        nxt = [x / s for x in nxt]
        if max(abs(a - b) for a, b in zip(nxt, vec)) < 1e-12:
            vec = nxt
            break
        vec = nxt
    return vec


def analyze(matrix):
    """Hitung bobot, lambda-max, CI, CR, dan status konsistensi."""
    n = len(matrix)
    w = priority_vector(matrix)
    aw = [sum(matrix[i][j] * w[j] for j in range(n)) for i in range(n)]
    lam = sum(aw[i] / w[i] for i in range(n)) / n
    ci = (lam - n) / (n - 1) if n > 1 else 0.0
    ri = RI.get(n, 1.59)
    cr = ci / ri if ri > 0 else 0.0
    cr = max(cr, 0.0)
    return {"weights": w, "lambda_max": lam, "ci": max(ci, 0.0), "ri": ri,
            "cr": cr, "consistent": cr <= CR_LIMIT, "n": n}


def compute(matrix, weights, types):
    """Skor alternatif dengan bobot AHP (``weights`` sudah berasal dari analyze)."""
    return saw.compute(matrix, weights, types)
