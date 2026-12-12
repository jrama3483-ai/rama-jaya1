"""Orkestrasi alur pengolahan data seleksi.

Alur:
  1. Validasi kelengkapan data & konversi/skoring 10 kriteria
  2. Evaluasi hard rule (pisahkan yang gugur beserta alasannya)
  3. Hitung skor SPK metode terpilih & ranking
  4. Terapkan kuota -> status akhir (Lolos / Cadangan / Gugur)
"""
from database import repository as repo
from rules import hard_rules
from rules.criteria import check_completeness, criteria_vector
from services.quota import STATUS_CADANGAN, STATUS_GUGUR, STATUS_LOLOS, apply_quota
from spk_methods import METHODS, ahp
from spk_methods.base import normalize_weights


class ProcessingError(Exception):
    """Kesalahan yang aman ditampilkan langsung ke pengguna."""


def get_effective_weights(method_key, criteria):
    """Bobot yang benar-benar dipakai (AHP -> dari matriks, lainnya -> dari konfigurasi)."""
    if METHODS[method_key]["uses_ahp"]:
        info = ahp.analyze(repo.get_setting("ahp_matrix"))
        if not info["consistent"]:
            raise ProcessingError(
                f"Matriks AHP tidak konsisten (CR = {info['cr']:.3f} > 0,1). "
                "Perbaiki perbandingan berpasangan di Konfigurasi > AHP sebelum memproses.")
        return info["weights"], info
    return normalize_weights([c["weight"] for c in criteria]), None


def run_selection(method_key, user_name, note=""):
    if method_key not in METHODS:
        raise ProcessingError("Metode SPK tidak dikenal.")
    candidates = repo.list_candidates()
    if not candidates:
        raise ProcessingError("Belum ada data calon penerima. Tambahkan atau impor data terlebih dahulu.")

    criteria = repo.get_criteria()
    rules = repo.get_hard_rules()
    types = [c["type"] for c in criteria]
    weights, ahp_info = get_effective_weights(method_key, criteria)

    # Tahap 1 & 2: kelengkapan data + hard rule
    eligible, failed = [], []
    for c in candidates:
        missing = check_completeness(c)
        if missing:
            failed.append((c, ["Data tidak lengkap/tidak valid: " + ", ".join(missing)]))
            continue
        reasons = hard_rules.evaluate(c, rules)
        if reasons:
            failed.append((c, reasons))
        else:
            eligible.append(c)

    # Tahap 3: skor & ranking (hanya kandidat yang lolos hard rule)
    ranked = []
    if eligible:
        matrix = [criteria_vector(c) for c in eligible]
        scores = METHODS[method_key]["compute"](matrix, weights, types)
        ranked = sorted(
            ({"c": c, "score": round(s, 8)} for c, s in zip(eligible, scores)),
            key=lambda d: (-d["score"], d["c"]["desil"], d["c"]["pendapatan"], d["c"]["id"]))

    # Tahap 4: kuota
    quota_mode = repo.get_setting("quota_mode", "global")
    quota_total = int(repo.get_setting("quota_total", 0))
    per_wilayah = repo.get_setting("quota_wilayah", {})
    statuses = apply_quota([{"wilayah": d["c"]["wilayah"]} for d in ranked],
                           quota_mode, quota_total, per_wilayah)

    results = []
    for idx, (d, st) in enumerate(zip(ranked, statuses), start=1):
        c = d["c"]
        results.append(dict(candidate_id=c["id"], nik=c["nik"], nama=c["nama"], wilayah=c["wilayah"],
                            desil=c["desil"], pendapatan=c["pendapatan"], rank=idx,
                            score=d["score"], status=st, reasons=""))
    for c, reasons in failed:
        results.append(dict(candidate_id=c["id"], nik=c["nik"], nama=c["nama"], wilayah=c["wilayah"],
                            desil=c["desil"], pendapatan=c["pendapatan"], rank=None, score=None,
                            status=STATUS_GUGUR, reasons="; ".join(reasons)))

    n_rec = sum(1 for r in results if r["status"] == STATUS_LOLOS)
    n_res = sum(1 for r in results if r["status"] == STATUS_CADANGAN)
    total_quota = quota_total if quota_mode == "global" else sum(int(v) for v in per_wilayah.values())
    info = dict(
        user_name=user_name, method=method_key, quota_mode=quota_mode,
        quota_total=int(total_quota), total=len(candidates), passed=len(ranked),
        failed=len(failed), recommended=n_rec, reserve=n_res, note=note,
        config=dict(
            criteria=[dict(key=c["key"], label=c["label"], type=c["type"], weight=round(w, 6))
                      for c, w in zip(criteria, weights)],
            hard_rules={k: dict(enabled=v["enabled"], value=v["raw"]) for k, v in rules.items()},
            quota_wilayah=per_wilayah if quota_mode == "wilayah" else None,
            ahp_cr=round(ahp_info["cr"], 4) if ahp_info else None))
    run_id = repo.create_run(info, results)
    return run_id, info
