"""Alokasi kuota penerima.

Input ``ranked`` sudah terurut dari skor tertinggi. Fungsi mengembalikan
status per elemen: "LOLOS" (Direkomendasikan / Lolos Kuota) atau
"CADANGAN" (lulus hard rule tetapi di luar kuota).
"""

STATUS_LOLOS = "LOLOS"
STATUS_CADANGAN = "CADANGAN"
STATUS_GUGUR = "GUGUR"

STATUS_LABEL = {
    STATUS_LOLOS: "Lolos Kuota",
    STATUS_CADANGAN: "Cadangan",
    STATUS_GUGUR: "Gugur Hard Rule",
}


def apply_quota(ranked, mode="global", total=0, per_wilayah=None):
    """Tentukan status kuota.

    mode "global"  : ``total`` penerima teratas secara keseluruhan.
    mode "wilayah" : tiap wilayah punya kuota sendiri (``per_wilayah``);
                     wilayah yang tidak terdaftar dianggap berkuota 0.
    ``ranked``: list dict dengan kunci "wilayah" (urut skor menurun).
    """
    statuses = []
    if mode == "wilayah":
        per_wilayah = per_wilayah or {}
        used = {}
        for item in ranked:
            w = item["wilayah"]
            used[w] = used.get(w, 0)
            if used[w] < int(per_wilayah.get(w, 0)):
                statuses.append(STATUS_LOLOS)
                used[w] += 1
            else:
                statuses.append(STATUS_CADANGAN)
    else:
        for idx, _ in enumerate(ranked):
            statuses.append(STATUS_LOLOS if idx < int(total) else STATUS_CADANGAN)
    return statuses
