"""Logika bisnis: alur pasien -> antrean -> EMR -> tagihan -> stok."""
from datetime import date, datetime
from db import q, one, run, conn
import validators as V
from validators import ValidationError, AllergyWarning

today = lambda: date.today().isoformat()
ACTIVE = ("Menunggu", "Sedang Diperiksa")

# ---- Pasien
def save_patient(f, pid=None, allergy_only=False):
    if allergy_only:
        return run("UPDATE patients SET allergies=? WHERE id=?", (f.get("allergies", "").strip(), pid))
    d = (V.required(f.get("name"), "Nama"), V.phone(f.get("phone")), V.past_date(f.get("dob")), f.get("allergies", "").strip())
    if pid: run("UPDATE patients SET name=?,phone=?,dob=?,allergies=? WHERE id=?", d + (pid,))
    else: return run("INSERT INTO patients(name,phone,dob,allergies) VALUES(?,?,?,?)", d)

# ---- Antrean
def register_visit(pid, did):
    if not one("SELECT 1 FROM patients WHERE id=?", (pid,)): raise ValidationError("Pilih pasien yang valid.")
    if not one("SELECT 1 FROM doctors WHERE id=?", (did,)): raise ValidationError("Pilih dokter yang valid.")
    if one("SELECT 1 FROM visits WHERE patient_id=? AND date=? AND status IN ('Menunggu','Sedang Diperiksa')", (pid, today())):
        raise ValidationError("Pasien ini sudah memiliki antrean aktif hari ini.")
    n = one("SELECT COUNT(*) c FROM visits WHERE date=?", (today(),))["c"] + 1
    return run("INSERT INTO visits(patient_id,doctor_id,date,queue_no) VALUES(?,?,?,?)", (pid, did, today(), n))

def set_status(vid, new):
    v = get_visit(vid)
    ok = {"Menunggu": {"Sedang Diperiksa", "Batal"}, "Sedang Diperiksa": {"Batal"}}
    if new not in ok.get(v["status"], set()): raise ValidationError(f"Status {v['status']} tidak dapat diubah ke {new}.")
    run("UPDATE visits SET status=? WHERE id=?", (new, vid))

def get_visit(vid):
    v = one("""SELECT v.*, p.name pname, p.allergies, p.phone, p.dob, d.name dname FROM visits v
               JOIN patients p ON p.id=v.patient_id JOIN doctors d ON d.id=v.doctor_id WHERE v.id=?""", (vid,))
    if not v: raise ValidationError("Kunjungan tidak ditemukan.")
    return v

# ---- EMR, resep & tindakan
def _need_exam(vid):
    v = get_visit(vid)
    if v["status"] != "Sedang Diperiksa": raise ValidationError("EMR hanya dapat diubah saat status Sedang Diperiksa.")
    return v

def save_emr(vid, diagnosis, notes):
    _need_exam(vid)
    run("UPDATE visits SET diagnosis=?,notes=? WHERE id=?", (V.required(diagnosis, "Diagnosis"), notes.strip(), vid))

def allergy_hit(allergies, drug):
    hay = f"{drug['name']} {drug['klass']}".lower()
    return [a.strip() for a in (allergies or "").lower().split(",") if a.strip() and a.strip() in hay]

def add_item(vid, kind, ref, qty, force=False):
    v = _need_exam(vid)
    qty = V.number(qty, "Jumlah", integer=True)
    if qty < 1: raise ValidationError("Jumlah minimal 1.")
    if kind == "obat":
        d = one("SELECT * FROM drugs WHERE id=?", (ref,))
        if not d: raise ValidationError("Obat tidak ditemukan.")
        used = one("SELECT COALESCE(SUM(qty),0) s FROM visit_items WHERE visit_id=? AND kind='obat' AND ref_id=?", (vid, ref))["s"]
        if qty + used > d["stock"]: raise ValidationError(f"Jumlah melebihi stok tersedia ({d['stock']}) untuk {d['name']}.")
        hit = allergy_hit(v["allergies"], d)
        if hit and not force:
            raise AllergyWarning(f"PERINGATAN ALERGI: pasien alergi {', '.join(hit)}. Centang konfirmasi jika tetap diresepkan.")
    else:
        d = one("SELECT * FROM services WHERE id=?", (ref,))
        if not d: raise ValidationError("Tindakan tidak ditemukan.")
    run("INSERT INTO visit_items(visit_id,kind,ref_id,name,qty,price) VALUES(?,?,?,?,?,?)", (vid, kind, ref, d["name"], qty, d["price"]))

def remove_item(vid, iid):
    _need_exam(vid); run("DELETE FROM visit_items WHERE id=? AND visit_id=?", (iid, vid))

def finish_visit(vid):
    """Selesaikan kunjungan: validasi stok, kurangi stok, buat tagihan - satu transaksi."""
    v = _need_exam(vid)
    if not v["diagnosis"]: raise ValidationError("Isi dan simpan diagnosis sebelum menyelesaikan pemeriksaan.")
    c = conn(); items = q("SELECT * FROM visit_items WHERE visit_id=?", (vid,))
    need = {}
    for i in items:
        if i["kind"] == "obat": need[i["ref_id"]] = need.get(i["ref_id"], 0) + i["qty"]
    for rid, n in need.items():
        d = one("SELECT name,stock FROM drugs WHERE id=?", (rid,))
        if not d or d["stock"] < n: raise ValidationError(f"Stok {d['name'] if d else 'obat'} tidak cukup saat finalisasi.")
    try:
        for rid, n in need.items(): c.execute("UPDATE drugs SET stock=stock-? WHERE id=?", (n, rid))
        fee = one("SELECT price FROM services WHERE name='Konsultasi'")
        total = (fee["price"] if fee else 0) + sum(i["qty"] * i["price"] for i in items)
        c.execute("INSERT INTO invoices(visit_id,total,created_at) VALUES(?,?,?)", (vid, total, datetime.now().isoformat(" ", "seconds")))
        c.execute("UPDATE visits SET status='Selesai' WHERE id=?", (vid,)); c.commit()
    except Exception: c.rollback(); raise

# ---- Tagihan
def invoice_lines(vid):
    fee = one("SELECT price FROM services WHERE name='Konsultasi'")
    lines = [("Konsultasi", 1, fee["price"] if fee else 0)] if fee else []
    return lines + [(i["name"], i["qty"], i["price"]) for i in q("SELECT * FROM visit_items WHERE visit_id=?", (vid,))]

def pay(inv_id, method):
    inv = one("SELECT * FROM invoices WHERE id=?", (inv_id,))
    if not inv or inv["status"] == "Lunas": raise ValidationError("Tagihan tidak ditemukan atau sudah lunas.")
    if method not in ("Tunai", "Transfer", "QRIS"): raise ValidationError("Pilih metode pembayaran.")
    run("UPDATE invoices SET status='Lunas',method=?,paid_at=? WHERE id=?", (method, datetime.now().isoformat(" ", "seconds"), inv_id))

# ---- Dashboard (dihitung langsung dari data -> selalu sinkron)
def metrics():
    st = {r["status"]: r["n"] for r in q("SELECT status,COUNT(*) n FROM visits WHERE date=? GROUP BY status", (today(),))}
    rev = one("SELECT COALESCE(SUM(total),0) s FROM invoices WHERE status='Lunas' AND date(paid_at)=?", (today(),))["s"]
    return [("Pasien terdaftar", one("SELECT COUNT(*) c FROM patients")["c"]), ("Menunggu", st.get("Menunggu", 0)),
            ("Sedang diperiksa", st.get("Sedang Diperiksa", 0)), ("Selesai hari ini", st.get("Selesai", 0)),
            ("Tagihan belum bayar", one("SELECT COUNT(*) c FROM invoices WHERE status='Belum Bayar'")["c"]),
            ("Pendapatan hari ini", rev), ("Obat stok menipis (≤10)", one("SELECT COUNT(*) c FROM drugs WHERE stock<=10")["c"])]
