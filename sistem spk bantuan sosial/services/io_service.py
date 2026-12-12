"""Impor & ekspor data calon penerima (CSV / Excel) serta template unduhan."""
import csv
import io
import re

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill

from database import repository as repo
from rules.criteria import OPTIONS
from rules.validation import validate_candidate

# kolom file  ->  field database
TEMPLATE_COLUMNS = [
    ("nik", "nik"), ("nama", "nama"), ("wilayah", "wilayah"), ("umur", "umur"),
    ("pekerjaan", "pekerjaan"), ("status_perkawinan", "status_kawin"), ("desil", "desil"),
    ("kondisi_rumah", "kondisi_rumah"), ("jumlah_tanggungan", "tanggungan"),
    ("pendapatan", "pendapatan"), ("pendidikan", "pendidikan"),
    ("disabilitas", "disabilitas"), ("aset", "aset"),
]
ALIASES = {
    "status_kawin": "status_perkawinan", "status": "status_perkawinan",
    "tanggungan": "jumlah_tanggungan", "jml_tanggungan": "jumlah_tanggungan",
    "rumah": "kondisi_rumah", "income": "pendapatan", "penghasilan": "pendapatan",
}
SAMPLE_ROW = ["3201010101010001", "Contoh Nama", "Desa Sukamaju", 45, "Buruh Harian Lepas",
              "Menikah", 2, "Rusak Sedang", 4, 900000, "SD", "Tidak Ada", "Sepeda Motor"]
MAX_ROWS = 5000


class ImportError_(Exception):
    """Kesalahan format file impor (aman ditampilkan ke pengguna)."""


def _norm_header(h):
    h = re.sub(r"[\s\-]+", "_", str(h or "").strip().lower())
    return ALIASES.get(h, h)


def template_csv():
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow([c[0] for c in TEMPLATE_COLUMNS])
    w.writerow(SAMPLE_ROW)
    return ("﻿" + buf.getvalue()).encode("utf-8")


def template_xlsx():
    wb = Workbook()
    ws = wb.active
    ws.title = "Data"
    ws.append([c[0] for c in TEMPLATE_COLUMNS])
    ws.append(SAMPLE_ROW)
    _style_header(ws)
    for col in ws.columns:
        ws.column_dimensions[col[0].column_letter].width = 22
    # NIK harus teks agar tidak diubah Excel menjadi angka ilmiah
    for row in ws.iter_rows(min_row=2, max_col=1):
        for cell in row:
            cell.number_format = "@"
    guide = wb.create_sheet("Panduan")
    guide.append(["Kolom", "Nilai yang diizinkan"])
    guide.append(["nik", "16 digit angka (tulis sebagai teks)"])
    guide.append(["nama / wilayah", "Teks bebas"])
    guide.append(["umur", "Bilangan bulat 0-120"])
    guide.append(["desil", "Bilangan bulat 1-10"])
    guide.append(["jumlah_tanggungan", "Bilangan bulat 0-30"])
    guide.append(["pendapatan", "Rupiah per bulan, angka bulat >= 0"])
    for key, col in [("pekerjaan", "pekerjaan"), ("status_kawin", "status_perkawinan"),
                     ("kondisi_rumah", "kondisi_rumah"), ("pendidikan", "pendidikan"),
                     ("disabilitas", "disabilitas"), ("aset", "aset")]:
        guide.append([col, " | ".join(OPTIONS[key])])
    _style_header(guide)
    guide.column_dimensions["A"].width = 22
    guide.column_dimensions["B"].width = 110
    return _wb_bytes(wb)


def _style_header(ws):
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="0F766E")
        cell.alignment = Alignment(vertical="center")


def _wb_bytes(wb):
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _read_rows(filename, content):
    """Baca file -> (header_ternormalisasi, list[list nilai])."""
    name = (filename or "").lower()
    if name.endswith(".csv"):
        text = None
        for enc in ("utf-8-sig", "cp1252", "latin-1"):
            try:
                text = content.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        sample = text[:2048]
        delim = ";" if sample.count(";") > sample.count(",") else ","
        rows = list(csv.reader(io.StringIO(text), delimiter=delim))
    elif name.endswith((".xlsx", ".xlsm")):
        try:
            wb = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        except Exception as exc:  # file korup / bukan xlsx
            raise ImportError_("File Excel tidak dapat dibaca. Pastikan formatnya .xlsx yang valid.") from exc
        ws = wb["Data"] if "Data" in wb.sheetnames else wb.worksheets[0]
        rows = [["" if v is None else v for v in r] for r in ws.iter_rows(values_only=True)]
    else:
        raise ImportError_("Format file tidak didukung. Gunakan .csv atau .xlsx.")
    rows = [r for r in rows if any(str(v).strip() for v in r)]
    if not rows:
        raise ImportError_("File kosong.")
    return [_norm_header(h) for h in rows[0]], rows[1:]


def import_candidates(filename, content):
    """Impor file; return laporan {total, inserted, updated, failed:[{row, nik, errors}]}."""
    header, body = _read_rows(filename, content)
    needed = [c[0] for c in TEMPLATE_COLUMNS]
    missing = [c for c in needed if c not in header]
    if missing:
        raise ImportError_("Kolom wajib tidak ditemukan: " + ", ".join(missing) +
                           ". Unduh template untuk melihat format yang benar.")
    if len(body) > MAX_ROWS:
        raise ImportError_(f"Maksimal {MAX_ROWS} baris per impor.")
    idx = {name: header.index(name) for name in needed}

    report = dict(total=len(body), inserted=0, updated=0, failed=[])
    seen = set()
    for n, row in enumerate(body, start=2):          # baris 1 = header
        raw = {field: (row[idx[col]] if idx[col] < len(row) else "") for col, field in TEMPLATE_COLUMNS}
        clean, errors = validate_candidate(raw)
        if not errors and clean["nik"] in seen:
            errors["nik"] = "NIK duplikat di dalam file."
        if errors:
            report["failed"].append(dict(row=n, nik=str(raw.get("nik", "")), nama=str(raw.get("nama", "")),
                                         errors=list(errors.values())))
            continue
        seen.add(clean["nik"])
        existing = repo.get_candidate_by_nik(clean["nik"])
        if existing:
            repo.update_candidate(existing["id"], clean)
            report["updated"] += 1
        else:
            repo.insert_candidate(clean)
            report["inserted"] += 1
    return report


# ------------------------------------------------------------- ekspor
def candidates_rows():
    header = [c[0] for c in TEMPLATE_COLUMNS]
    rows = [[r[field] for _, field in TEMPLATE_COLUMNS] for r in repo.list_candidates()]
    return header, rows


def rows_to_csv(header, rows):
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(header)
    for r in rows:
        w.writerow(["" if v is None else v for v in r])
    return ("﻿" + buf.getvalue()).encode("utf-8")


def rows_to_xlsx(header, rows, title="Data", text_cols=()):
    wb = Workbook()
    ws = wb.active
    ws.title = title[:31]
    ws.append(header)
    for r in rows:
        ws.append(list(r))
    _style_header(ws)
    for i, col in enumerate(ws.columns):
        width = max(len(str(c.value)) if c.value is not None else 0 for c in col)
        ws.column_dimensions[col[0].column_letter].width = min(max(12, width + 2), 60)
    for c in text_cols:
        for cell in ws[c][1:]:
            cell.number_format = "@"
    ws.freeze_panes = "A2"
    return _wb_bytes(wb)
