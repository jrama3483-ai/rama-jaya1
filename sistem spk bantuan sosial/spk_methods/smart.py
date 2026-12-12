"""SMART - Simple Multi-Attribute Rating Technique.

Langkah:
  1. Bobot dinormalisasi (total 1).
  2. Utilitas per kriteria (skala 0-1):
        benefit u = (x - min) / (max - min)
        cost    u = (max - x) / (max - min)
     Bila max == min (semua nilai sama) utilitas = 1 (tidak membedakan).
  3. Skor = sum_j (w_j * u_ij)
"""
from spk_methods.base import columns


def compute(matrix, weights, types):
    n = len(matrix)
    scores = [0.0] * n
    for j, col in enumerate(columns(matrix)):
        mn, mx = min(col), max(col)
        span = mx - mn
        for i, x in enumerate(col):
            if span == 0:
                u = 1.0
            elif types[j] == "benefit":
                u = (x - mn) / span
            else:
                u = (mx - x) / span
            scores[i] += weights[j] * u
    return scores
