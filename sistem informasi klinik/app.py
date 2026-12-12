import os, sqlite3
from functools import wraps
from werkzeug.security import generate_password_hash, check_password_hash
from flask import Flask, render_template, request, redirect, session, flash, abort
import db, rbac, services as S
from validators import ValidationError, AllergyWarning, required, number

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-only-change-me")
app.teardown_appcontext(db.close)
db.init()

# Konfigurasi master data: satu halaman generik untuk dokter, obat, layanan
MASTER = {
  "doctors": ("doctors", "Jadwal & Manajemen Dokter", "schedule.view", [("name", "Nama", "text"), ("specialty", "Spesialis", "text"), ("schedule", "Jadwal", "text")]),
  "drugs": ("drugs", "Inventaris Obat", "drugs.view", [("name", "Nama", "text"), ("klass", "Golongan", "text"), ("stock", "Stok", "int"), ("price", "Harga", "num")]),
  "services": ("services", "Layanan & Tarif", "services.view", [("name", "Nama", "text"), ("price", "Tarif", "num")]),
}

@app.context_processor
def ctx():
    role = session.get("role", "")
    return dict(role=role, uname=session.get("uname", ""), can=lambda p: rbac.can(role, p), clinic="Klinik Sehat Sentosa",
                menu=[m for m in rbac.MENU if rbac.can(role, m[2])], rp=lambda n: "Rp {:,.0f}".format(n or 0).replace(",", "."))

def need(perm):
    def deco(fn):
        @wraps(fn)
        def w(*a, **k):
            if not rbac.can(session.get("role", ""), perm): abort(403)
            return fn(*a, **k)
        return w
    return deco

@app.errorhandler(AllergyWarning)
def _allergy(e): flash(str(e), "warn"); return redirect(request.referrer or "/")
@app.errorhandler(ValidationError)
def _val(e): flash(str(e), "error"); return redirect(request.referrer or "/")
@app.errorhandler(sqlite3.IntegrityError)
def _int(e): flash("Data tidak dapat dihapus/disimpan karena masih terkait data lain.", "error"); return redirect(request.referrer or "/")
@app.errorhandler(403)
def _403(e): return render_template("page.html", title="Akses ditolak", msg="Peran Anda tidak memiliki izin untuk aksi atau halaman ini."), 403

def back(url): return redirect(request.referrer or url)

@app.before_request
def guard():
    if request.endpoint not in ("login", "static") and "uid" not in session: return redirect("/login")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        u = db.one("SELECT * FROM users WHERE username=?", (request.form.get("username", "").strip().lower(),))
        if u and check_password_hash(u["pw"], request.form.get("password", "")):
            session.clear(); session.update(uid=u["id"], role=u["role"], uname=u["name"]); return redirect("/")
        flash("Username atau password salah.", "error")
    return render_template("login.html", title="Masuk")

@app.post("/logout")
def logout(): session.clear(); return redirect("/login")

@app.route("/users", methods=["GET", "POST"])
@need("users.manage")
def users():
    if request.method == "POST":
        f, uid = request.form, request.form.get("id", type=int)
        name, role = required(f.get("name"), "Nama"), f.get("role")
        if role not in rbac.ROLES: raise ValidationError("Peran tidak valid.")
        pw = f.get("password", "")
        if pw or not uid:
            if len(pw) < 6: raise ValidationError("Password minimal 6 karakter.")
        if uid:
            db.run("UPDATE users SET name=?,role=? WHERE id=?", (name, role, uid))
            if pw: db.run("UPDATE users SET pw=? WHERE id=?", (generate_password_hash(pw), uid))
        else:
            un = required(f.get("username"), "Username").lower()
            if db.one("SELECT 1 FROM users WHERE username=?", (un,)): raise ValidationError("Username sudah dipakai.")
            db.run("INSERT INTO users(name,username,pw,role) VALUES(?,?,?,?)", (name, un, generate_password_hash(pw), role))
        flash("Pengguna disimpan.", "ok"); return redirect("/users")
    return render_template("users.html", title="Manajemen Pengguna", rows=db.q("SELECT * FROM users ORDER BY role,name"), roles=rbac.ROLES)

@app.post("/users/<int:uid>/delete")
@need("users.manage")
def user_del(uid):
    if uid == session.get("uid"): raise ValidationError("Anda tidak dapat menghapus akun yang sedang dipakai.")
    db.run("DELETE FROM users WHERE id=?", (uid,)); flash("Pengguna dihapus.", "ok"); return redirect("/users")

@app.get("/")
@need("dashboard")
def dashboard():
    recent = db.q("""SELECT v.id,v.queue_no,v.status,p.name pname,d.name dname FROM visits v JOIN patients p ON p.id=v.patient_id
                     JOIN doctors d ON d.id=v.doctor_id WHERE v.date=? ORDER BY v.id DESC LIMIT 8""", (S.today(),))
    return render_template("dashboard.html", title="Dashboard", m=S.metrics(), recent=recent)

# ---- Pasien
@app.route("/patients", methods=["GET", "POST"])
@need("patient.view")
def patients():
    if request.method == "POST":
        if not rbac.can(session.get("role", ""), "patient.write"): abort(403)
        pid = S.save_patient(request.form); flash("Pasien baru berhasil didaftarkan.", "ok")
        return redirect(f"/patients/{pid}")
    s = request.args.get("q", "").strip()
    rows = db.q("SELECT * FROM patients WHERE name LIKE ? OR phone LIKE ? ORDER BY name", (f"%{s}%", f"%{s}%"))
    return render_template("patients.html", title="Pasien", rows=rows, s=s)

@app.route("/patients/<int:pid>", methods=["GET", "POST"])
@need("patient.view")
def patient(pid):
    p = db.one("SELECT * FROM patients WHERE id=?", (pid,)) or abort(404)
    r = session.get("role", "")
    if request.method == "POST":
        if rbac.can(r, "patient.write"): S.save_patient(request.form, pid)
        elif rbac.can(r, "patient.allergy"): S.save_patient(request.form, pid, allergy_only=True)
        else: abort(403)
        flash("Data pasien diperbarui.", "ok"); return redirect(request.path)
    hist = db.q("""SELECT v.*, d.name dname, i.id inv, i.status istatus, i.total FROM visits v JOIN doctors d ON d.id=v.doctor_id
                   LEFT JOIN invoices i ON i.visit_id=v.id WHERE v.patient_id=? ORDER BY v.date DESC, v.id DESC""", (pid,))
    return render_template("patient.html", title=p["name"], p=p, hist=hist)

@app.post("/patients/<int:pid>/delete")
@need("patient.delete")
def patient_delete(pid): db.run("DELETE FROM patients WHERE id=?", (pid,)); flash("Pasien dihapus.", "ok"); return redirect("/patients")

# ---- Antrean
@app.route("/queue", methods=["GET", "POST"])
@need("queue.view")
def queue():
    if request.method == "POST":
        if not rbac.can(session.get("role", ""), "queue.write"): abort(403)
        S.register_visit(request.form.get("patient_id", type=int), request.form.get("doctor_id", type=int))
        flash("Antrean berhasil dibuat.", "ok"); return redirect("/queue")
    st = request.args.get("status", "")
    rows = db.q("""SELECT v.*, p.name pname, p.allergies, d.name dname FROM visits v JOIN patients p ON p.id=v.patient_id
                   JOIN doctors d ON d.id=v.doctor_id WHERE v.date=? AND (?='' OR v.status=?) ORDER BY v.queue_no""", (S.today(), st, st))
    return render_template("queue.html", title="Antrean Hari Ini", rows=rows, st=st,
                           patients=db.q("SELECT id,name FROM patients ORDER BY name"), doctors=db.q("SELECT * FROM doctors ORDER BY name"))

@app.post("/visit/<int:vid>/status")
def visit_status(vid):
    new, r = request.form.get("status"), session.get("role", "")
    need_perm = "queue.write" if new == "Batal" else "emr.write"
    if not rbac.can(r, need_perm) and not (new == "Batal" and rbac.can(r, "emr.write")): abort(403)
    S.set_status(vid, new); flash(f"Status diubah menjadi {new}.", "ok"); return back("/queue")

# ---- EMR
@app.get("/visit/<int:vid>")
@need("emr.view")
def visit(vid):
    v = S.get_visit(vid)
    items = db.q("SELECT * FROM visit_items WHERE visit_id=?", (vid,))
    return render_template("visit.html", title="EMR", v=v, items=items, drugs=db.q("SELECT * FROM drugs ORDER BY name"),
                           svcs=db.q("SELECT * FROM services WHERE name!='Konsultasi' ORDER BY name"),
                           hist=db.q("SELECT date,diagnosis FROM visits WHERE patient_id=? AND id!=? AND status='Selesai' ORDER BY date DESC", (v["patient_id"], vid)))

@app.post("/visit/<int:vid>/emr")
@need("emr.write")
def emr(vid): S.save_emr(vid, request.form.get("diagnosis"), request.form.get("notes", "")); flash("Catatan medis disimpan.", "ok"); return back("/")

@app.post("/visit/<int:vid>/item")
@need("emr.write")
def item(vid):
    S.add_item(vid, request.form.get("kind"), request.form.get("ref", type=int), request.form.get("qty"), bool(request.form.get("force")))
    flash("Item ditambahkan.", "ok"); return back("/")

@app.post("/visit/<int:vid>/item/<int:iid>/delete")
@need("emr.write")
def item_del(vid, iid): S.remove_item(vid, iid); return back("/")

@app.post("/visit/<int:vid>/finish")
@need("emr.write")
def finish(vid): S.finish_visit(vid); flash("Pemeriksaan selesai. Tagihan dibuat & stok obat disesuaikan.", "ok"); return redirect("/queue")

@app.get("/visit/<int:vid>/summary")
@need("emr.view")
def summary(vid):
    return render_template("summary.html", title="Ringkasan Kunjungan", v=S.get_visit(vid), items=db.q("SELECT * FROM visit_items WHERE visit_id=?", (vid,)))

# ---- Kasir
@app.get("/billing")
@need("billing.view")
def billing():
    st = request.args.get("status", "")
    rows = db.q("""SELECT i.*, p.name pname, v.queue_no FROM invoices i JOIN visits v ON v.id=i.visit_id JOIN patients p ON p.id=v.patient_id
                   WHERE (?='' OR i.status=?) ORDER BY i.id DESC""", (st, st))
    return render_template("billing.html", title="Kasir", rows=rows, st=st)

@app.post("/billing/<int:iid>/pay")
@need("billing.pay")
def pay(iid): S.pay(iid, request.form.get("method")); flash("Pembayaran dicatat: LUNAS.", "ok"); return redirect(f"/billing/{iid}/receipt")

@app.get("/billing/<int:iid>/receipt")
@need("billing.view")
def receipt(iid):
    inv = db.one("SELECT i.*, p.name pname FROM invoices i JOIN visits v ON v.id=i.visit_id JOIN patients p ON p.id=v.patient_id WHERE i.id=?", (iid,)) or abort(404)
    return render_template("receipt.html", title="Bukti Pembayaran", inv=inv, lines=S.invoice_lines(inv["visit_id"]))

# ---- Master data (dokter, obat, layanan)
@app.route("/master/<kind>", methods=["GET", "POST"])
def master(kind):
    cfg = MASTER.get(kind) or abort(404)
    table, title, vperm, fields = cfg; r = session.get("role", "")
    if not rbac.can(r, vperm): abort(403)
    if request.method == "POST":
        if not rbac.can(r, "master.write"): abort(403)
        save_master(kind, request.form, request.form.get("id", type=int)); flash("Data disimpan.", "ok"); return redirect(request.path)
    return render_template("master.html", title=title, kind=kind, fields=fields, rows=db.q(f"SELECT * FROM {table} ORDER BY name"))

@app.post("/master/<kind>/<int:rid>/delete")
@need("master.write")
def master_del(kind, rid):
    db.run(f"DELETE FROM {(MASTER.get(kind) or abort(404))[0]} WHERE id=?", (rid,)); flash("Data dihapus.", "ok"); return redirect(f"/master/{kind}")

def save_master(kind, f, rid=None):
    table, _, _, fields = MASTER[kind]; vals = []
    for col, label, typ in fields:
        vals.append(required(f.get(col), label) if col == "name" else number(f.get(col), label, typ == "int") if typ != "text" else f.get(col, "").strip())
    if rid: db.run(f"UPDATE {table} SET {','.join(c+'=?' for c,_,_ in fields)} WHERE id=?", vals + [rid])
    else: db.run(f"INSERT INTO {table}({','.join(c for c,_,_ in fields)}) VALUES({','.join('?'*len(fields))})", vals)

if __name__ == "__main__": app.run(debug=True)
