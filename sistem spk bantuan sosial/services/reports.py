"""Ekspor hasil peringkat: CSV, Excel, dan PDF."""
import io
import json

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from services.io_service import rows_to_csv, rows_to_xlsx
from services.quota import STATUS_LABEL
from services.utils import rupiah

HEADER = ["Peringkat", "NIK", "Nama", "Wilayah", "Desil", "Pendapatan (Rp)", "Skor",
          "Status", "Alasan Hard Rule"]


def result_rows(results):
    return [[r["rank"] if r["rank"] is not None else "-", r["nik"], r["nama"], r["wilayah"],
             r["desil"], r["pendapatan"],
             round(r["score"], 6) if r["score"] is not None else "-",
             STATUS_LABEL.get(r["status"], r["status"]), r["reasons"] or ""] for r in results]


def results_csv(results):
    return rows_to_csv(HEADER, result_rows(results))


def results_xlsx(results):
    return rows_to_xlsx(HEADER, result_rows(results), title="Hasil Seleksi", text_cols=("B",))


def results_pdf(run, results):
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=1.2 * cm, rightMargin=1.2 * cm,
                            topMargin=1.2 * cm, bottomMargin=1.2 * cm,
                            title=f"Laporan Seleksi Bansos #{run['id']}")
    styles = getSampleStyleSheet()
    small = styles["BodyText"].clone("small")
    small.fontSize = 7
    small.leading = 8.5
    elems = [
        Paragraph("Laporan Hasil Seleksi Penerima Bantuan Sosial", styles["Title"]),
        Paragraph(
            f"Perhitungan #{run['id']} &bull; Metode: <b>{run['method']}</b> &bull; {run['created_at']} "
            f"&bull; Oleh: {run['user_name']}<br/>Total calon: {run['total']} &bull; Lolos hard rule: "
            f"{run['passed']} &bull; Lolos kuota: {run['recommended']} &bull; Cadangan: {run['reserve']} "
            f"&bull; Gugur: {run['failed']}", styles["BodyText"]),
        Spacer(1, 0.3 * cm),
    ]
    data = [HEADER]
    for r in results:
        data.append([
            str(r["rank"] if r["rank"] is not None else "-"), r["nik"], Paragraph(r["nama"], small),
            Paragraph(r["wilayah"], small), str(r["desil"]), rupiah(r["pendapatan"]),
            f"{r['score']:.4f}" if r["score"] is not None else "-",
            STATUS_LABEL.get(r["status"], r["status"]), Paragraph(r["reasons"] or "", small)])
    widths = [1.6, 3.6, 3.6, 3.2, 1.2, 2.6, 1.6, 2.6, 6.8]
    table = Table(data, colWidths=[w * cm for w in widths], repeatRows=1)
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F766E")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTSIZE", (0, 0), (-1, -1), 7),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#CBD5E1")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
    ]
    for i, r in enumerate(results, start=1):
        tint = {"LOLOS": "#DCFCE7", "CADANGAN": "#FEF3C7", "GUGUR": "#FEE2E2"}.get(r["status"])
        if tint:
            style.append(("BACKGROUND", (7, i), (7, i), colors.HexColor(tint)))
    table.setStyle(TableStyle(style))
    elems.append(table)
    doc.build(elems)
    return buf.getvalue()
