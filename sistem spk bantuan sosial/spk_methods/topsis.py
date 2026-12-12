"""TOPSIS - Technique for Order of Preference by Similarity to Ideal Solution.

Langkah:
  1. Normalisasi vektor: r_ij = x_ij / sqrt(sum_i x_ij^2)
  2. Normalisasi terbobot: y_ij = w_j * r_ij
  3. Solusi ideal positif (A+) & negatif (A-) -- dibalik untuk kriteria cost
  4. Jarak D+ dan D- (Euclidean)
  5. Preferensi V_i = D- / (D+ + D-)
"""
import math

from spk_methods.base import columns


def compute(matrix, weights, types):
    n = len(matrix)
    m = len(weights)
    weighted = [[0.0] * m for _ in range(n)]
    for j, col in enumerate(columns(matrix)):
        denom = math.sqrt(sum(x * x for x in col)) or 1.0
        for i, x in enumerate(col):
            weighted[i][j] = weights[j] * x / denom

    best, worst = [], []
    for j, col in enumerate(columns(weighted)):
        hi, lo = max(col), min(col)
        if types[j] == "benefit":
            best.append(hi)
            worst.append(lo)
        else:
            best.append(lo)
            worst.append(hi)

    scores = []
    for row in weighted:
        d_pos = math.sqrt(sum((row[j] - best[j]) ** 2 for j in range(m)))
        d_neg = math.sqrt(sum((row[j] - worst[j]) ** 2 for j in range(m)))
        total = d_pos + d_neg
        scores.append(d_neg / total if total > 0 else 0.0)
    return scores
