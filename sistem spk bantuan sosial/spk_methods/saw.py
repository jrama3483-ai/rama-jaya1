"""SAW - Simple Additive Weighting.

Langkah:
  1. Normalisasi: benefit r = x / max ; cost r = min / x
  2. Skor V_i = sum_j (w_j * r_ij)
"""
from spk_methods.base import columns, positive_shift


def compute(matrix, weights, types):
    n = len(matrix)
    scores = [0.0] * n
    for j, col in enumerate(columns(matrix)):
        col = positive_shift(col)
        if types[j] == "benefit":
            mx = max(col)
            r = [x / mx for x in col]
        else:
            mn = min(col)
            r = [mn / x for x in col]
        for i in range(n):
            scores[i] += weights[j] * r[i]
    return scores
