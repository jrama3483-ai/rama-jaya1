"""Registry metode SPK yang tersedia."""
from spk_methods import ahp, saw, smart, topsis

METHODS = {
    "SAW": dict(
        name="SAW", full="Simple Additive Weighting", compute=saw.compute, uses_ahp=False,
        desc="Penjumlahan terbobot dari nilai ternormalisasi (benefit: x/max, cost: min/x). "
             "Sederhana, cepat, dan mudah dijelaskan."),
    "AHP": dict(
        name="AHP", full="Analytical Hierarchy Process", compute=ahp.compute, uses_ahp=True,
        desc="Bobot diturunkan dari matriks perbandingan berpasangan dan wajib lolos uji "
             "konsistensi (CR <= 0,1). Cocok bila bobot ditentukan lewat penilaian pakar."),
    "TOPSIS": dict(
        name="TOPSIS", full="Technique for Order of Preference by Similarity to Ideal Solution",
        compute=topsis.compute, uses_ahp=False,
        desc="Alternatif terbaik paling dekat dengan solusi ideal positif dan paling jauh "
             "dari solusi ideal negatif."),
    "SMART": dict(
        name="SMART", full="Simple Multi-Attribute Rating Technique", compute=smart.compute,
        uses_ahp=False,
        desc="Utilitas linear min-max skala 0-1 per kriteria, lalu dijumlahkan dengan bobot."),
}
