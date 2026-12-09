import sqlite3, os, io
from datetime import datetime, date
from functools import wraps
from urllib.parse import quote
from flask import (Flask, g, request, session, redirect, url_for, render_template,
                   jsonify, flash, send_file, abort)
from werkzeug.security import generate_password_hash as gph, check_password_hash as cph
from werkzeug.utils import secure_filename
from openpyxl import Workbook, load_workbook

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "kasir.db")
UP = os.path.join(BASE, "static", "uploads")
os.makedirs(UP, exist_ok=True)
app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "ganti-kunci-rahasia-ini")
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT, email TEXT UNIQUE, password_hash TEXT, pin_hash TEXT, role TEXT, customer_id INTEGER);
CREATE TABLE IF NOT EXISTS store_settings(id INTEGER PRIMARY KEY, name TEXT, address TEXT, whatsapp TEXT, logo TEXT);
CREATE TABLE IF NOT EXISTS products(id INTEGER PRIMARY KEY, barcode TEXT UNIQUE, name TEXT, category TEXT, unit TEXT, cost_price INTEGER, sell_price INTEGER, stock REAL, min_stock REAL, image TEXT);
CREATE TABLE IF NOT EXISTS customers(id INTEGER PRIMARY KEY, name TEXT, phone TEXT, total_debt INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS transactions(id INTEGER PRIMARY KEY, invoice_no TEXT UNIQUE, created_at TEXT, user_id INTEGER, customer_id INTEGER,
  subtotal INTEGER, discount INTEGER, total INTEGER, method TEXT, paid INTEGER, change_amount INTEGER, status TEXT DEFAULT 'ok');
CREATE TABLE IF NOT EXISTS transaction_items(id INTEGER PRIMARY KEY, transaction_id INTEGER, product_id INTEGER, name TEXT, qty REAL, price INTEGER, cost_price_snapshot INTEGER);
CREATE TABLE IF NOT EXISTS expenses(id INTEGER PRIMARY KEY, created_at TEXT, note TEXT, amount INTEGER, user_id INTEGER);
CREATE TABLE IF NOT EXISTS banners(id INTEGER PRIMARY KEY, title TEXT, subtitle TEXT, code TEXT, theme TEXT DEFAULT 'gold', image TEXT, active INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS debt_payments(id INTEGER PRIMARY KEY, customer_id INTEGER, amount INTEGER, created_at TEXT);
"""

def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB)
        g.db.row_factory = sqlite3.Row
    return g.db

@app.teardown_appcontext
def _close(e):
    d = g.pop("db", None)
    if d: d.close()

def now(): return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

MORE = [("8999011","Tepung Terigu 1kg","Sembako","pcs",11000,13000,30,8),("8999012","Garam Dapur","Sembako","pcs",2000,3000,40,10),("8999013","Kecap Manis 135ml","Sembako","pcs",6500,8500,24,6),("8999014","Saos Sambal 275ml","Sembako","pcs",8000,10500,20,6),("8999015","Susu Kental Manis","Minuman","pcs",9500,12000,36,10),("8999016","Susu UHT 250ml","Minuman","pcs",4500,6000,48,12),("8999017","Sarden Kaleng","Makanan","pcs",9000,12000,24,6),("8999018","Bawang Merah","Sembako","kg",30000,36000,10,4),("8999019","Bawang Putih","Sembako","kg",28000,34000,10,4),("8999020","Cabai Merah","Sembako","kg",40000,50000,6,3),("8999021","Tomat","Sembako","kg",10000,14000,8,3),("8999022","Kentang","Sembako","kg",13000,17000,12,4),("8999023","Air Mineral 600ml","Minuman","pcs",2000,3500,96,24),("8999024","Teh Celup 25s","Minuman","dus",5500,7500,30,8),("8999025","Sirup Marjan","Minuman","pcs",14000,18000,12,4),("8999026","Kopi Hitam Sachet","Minuman","renteng",8000,11000,18,5),("8999027","Roti Tawar","Makanan","pcs",12000,15000,10,4),("8999028","Biskuit Roma","Makanan","pcs",7000,9500,25,6),("8999029","Wafer Tango","Makanan","pcs",1800,2500,60,15),("8999030","Permen Mix","Makanan","pcs",500,1000,200,50),("8999031","Cokelat Batang","Makanan","pcs",6000,8500,30,8),("8999032","Sosis Siap Makan","Makanan","pcs",1500,2500,60,15),("8999033","Kerupuk Udang","Makanan","pcs",7000,10000,20,5),("8999034","Mie Instan Soto","Makanan","pcs",2700,3500,80,20),("8999035","Rokok Kretek 12","Rokok","pcs",19000,22000,25,6),("8999036","Deterjen Bubuk 800g","Kebersihan","pcs",15000,19000,14,5),("8999037","Sabun Cuci Piring","Kebersihan","pcs",9000,12000,16,5),("8999038","Sampo Sachet","Kebersihan","renteng",9000,12000,20,6),("8999039","Pasta Gigi","Kebersihan","pcs",9000,12000,18,5),("8999040","Tisu Gulung","Kebersihan","pcs",4000,6000,30,8),("8999041","Pewangi Pakaian","Kebersihan","pcs",1000,2000,50,12),("8999042","Gas LPG 3kg","Lainnya","pcs",18000,22000,10,3),("8999043","Baterai AA","Lainnya","pcs",3000,5000,30,8),("8999044","Korek Api","Lainnya","pcs",1500,3000,50,12),("8999045","Plastik Kresek","Lainnya","kg",22000,28000,6,2),("8999046","Paracetamol Strip","Obat","pcs",2000,3500,40,10)]

def topup(c):
    if not c.execute("SELECT 1 FROM banners").fetchone():
        c.executemany("INSERT INTO banners(title,subtitle,code,theme) VALUES(?,?,?,?)", [
            ("Belanja Hemat Setiap Hari", "Pakai kode promo dan dapatkan diskon 5% untuk semua produk.", "HEMAT5", "gold"),
            ("Potongan Rp10.000", "Untuk belanja minimal Rp100.000. Berlaku untuk semua pembeli.", "UMKM10", "navy"),
            ("Stok Lengkap, Harga Bersahabat", "Sembako, minuman, makanan, dan kebutuhan rumah tangga.", "", "green")])
    c.execute("UPDATE users SET role='owner', name='Kasir' WHERE email='kasir@toko.id'")
    c.execute("DELETE FROM users WHERE email='owner@toko.id'")
    c.executemany("INSERT OR IGNORE INTO products(barcode,name,category,unit,cost_price,sell_price,stock,min_stock) VALUES(?,?,?,?,?,?,?,?)", MORE)
    for nm, em in [("Bu Sari", "sari@pembeli.id"), ("Pak Budi", "budi@pembeli.id")]:
        cu = c.execute("SELECT id FROM customers WHERE name=?", (nm,)).fetchone()
        if cu and not c.execute("SELECT 1 FROM users WHERE email=?", (em,)).fetchone():
            c.execute("INSERT INTO users(name,email,password_hash,pin_hash,role,customer_id) VALUES(?,?,?,?,?,?)", (nm, em, gph("pembeli123"), "", "customer", cu[0]))

def init_db():
    c = sqlite3.connect(DB); c.executescript(SCHEMA)
    for q in ("ALTER TABLE users ADD COLUMN customer_id INTEGER", "ALTER TABLE products ADD COLUMN image TEXT",
              "ALTER TABLE transactions ADD COLUMN online INTEGER DEFAULT 0", "ALTER TABLE transactions ADD COLUMN paid_claim INTEGER DEFAULT 0",
              "ALTER TABLE transactions ADD COLUMN notif_seen INTEGER DEFAULT 0"):
        try: c.execute(q)
        except sqlite3.OperationalError: pass
    if not c.execute("SELECT 1 FROM users").fetchone():
        c.execute("INSERT INTO users(name,email,password_hash,pin_hash,role) VALUES(?,?,?,?,?)",
                  ("Kasir", "kasir@toko.id", gph("kasir123"), gph("1234"), "owner"))
        c.execute("INSERT INTO store_settings(id,name,address,whatsapp) VALUES(1,'Warung Berkah','Jl. Merdeka No. 1, Medan','6281234567890')")
        prods = [("8999001","Beras Premium","Sembako","kg",12000,14000,50,10),("8999002","Minyak Goreng 1L","Sembako","pcs",16000,18500,30,8),
                 ("8999003","Gula Pasir","Sembako","kg",14000,16000,25,8),("8999004","Indomie Goreng","Makanan","pcs",2800,3500,100,20),
                 ("8999005","Teh Botol","Minuman","pcs",3500,5000,48,12),("8999006","Air Galon Isi Ulang","Minuman","pcs",5000,7000,15,5),
                 ("8999007","Rokok Filter 12","Rokok","pcs",21000,24000,20,5),("8999008","Sabun Mandi","Kebersihan","pcs",2500,3500,3,6),
                 ("8999009","Kopi Sachet","Minuman","renteng",9000,12000,22,6),("8999010","Telur Ayam","Sembako","kg",24000,27000,12,5)]
        c.executemany("INSERT INTO products(barcode,name,category,unit,cost_price,sell_price,stock,min_stock) VALUES(?,?,?,?,?,?,?,?)", prods)
        c.execute("INSERT INTO customers(name,phone,total_debt) VALUES('Bu Sari','6281300000001',0)")
        c.execute("INSERT INTO customers(name,phone,total_debt) VALUES('Pak Budi','6281300000002',0)")
        c.execute("INSERT INTO expenses(created_at,note,amount,user_id) VALUES(?,?,?,1)", (now(), "Beli plastik", 10000))
        c.commit(); seed = True
    else: seed = False
    topup(c)
    c.commit(); c.close()
    if seed:
        with app.app_context():
            make_tx(1, [(4, 5), (5, 2)], 0, "Tunai", 50000, None)
            make_tx(1, [(1, 2), (2, 1)], 0, "Kasbon", 0, 1)

def make_tx(uid, items, disc, method, paid, cust, pending=False):
    d = db(); sub = 0; rows = []
    for pid, qty in items:
        p = d.execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone()
        if not p or qty <= 0: raise ValueError("Produk tidak valid")
        if p["stock"] < qty: raise ValueError(f"Stok {p['name']} tidak cukup")
        sub += p["sell_price"] * qty; rows.append((p, qty))
    sub = int(round(sub)); disc = max(0, min(int(disc or 0), sub)); total = sub - disc
    if pending: paid = 0; change = 0
    elif method == "Kasbon":
        if not cust: raise ValueError("Pilih pelanggan untuk kasbon")
        paid = max(0, min(int(paid or 0), total)); change = 0
        d.execute("UPDATE customers SET total_debt=total_debt+? WHERE id=?", (total - paid, cust))
    else:
        paid = int(paid or 0)
        if paid < total: raise ValueError("Uang bayar kurang")
        change = paid - total
    today = date.today().strftime("%Y%m%d")
    n = d.execute("SELECT COUNT(*) FROM transactions WHERE invoice_no LIKE ?", (f"INV-{today}-%",)).fetchone()[0] + 1
    inv = f"INV-{today}-{n:04d}"
    cur = d.execute("INSERT INTO transactions(invoice_no,created_at,user_id,customer_id,subtotal,discount,total,method,paid,change_amount,status) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                    (inv, now(), uid, cust, sub, disc, total, method, paid, change, "pesanan" if pending else "ok"))
    tid = cur.lastrowid
    if pending: d.execute("UPDATE transactions SET online=1 WHERE id=?", (tid,))
    for p, q in rows:
        d.execute("INSERT INTO transaction_items(transaction_id,product_id,name,qty,price,cost_price_snapshot) VALUES(?,?,?,?,?,?)",
                  (tid, p["id"], p["name"], q, p["sell_price"], p["cost_price"]))
        d.execute("UPDATE products SET stock=stock-? WHERE id=?", (q, p["id"]))
    d.commit(); return tid

@app.template_filter("rp")
def rp(v): return "Rp" + f"{int(v or 0):,}".replace(",", ".")

@app.context_processor
def ctx():
    s = db().execute("SELECT * FROM store_settings WHERE id=1").fetchone() if os.path.exists(DB) else None
    bn = db().execute("SELECT * FROM banners ORDER BY id").fetchall() if s and session.get("user") else []
    return dict(store=s, me=session.get("user"), banners=bn)

def landing():
    u = session.get("user")
    return redirect(url_for("akun") if u and u["role"] == "customer" else url_for("kasir"))

@app.template_filter("imgurl")
def imgurl(v): return "" if not v else (v if v.startswith("http") else url_for("static", filename="uploads/" + v))

def login_required(role=None, cust=False):
    def deco(f):
        @wraps(f)
        def w(*a, **k):
            u = session.get("user")
            if not u: return redirect(url_for("login"))
            if (u["role"] == "customer" and not cust and role != "customer") or (role and u["role"] != role):
                flash("Anda tidak punya akses ke halaman itu.", "err"); return landing()
            return f(*a, **k)
        return w
    return deco

@app.route("/")
def home(): return landing() if session.get("user") else redirect(url_for("login"))

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        ident = request.form.get("ident", "").strip(); pw = request.form.get("password", "")
        users = db().execute("SELECT * FROM users").fetchall(); found = None
        if ident.isdigit() and not pw:  # login PIN
            found = next((u for u in users if u["pin_hash"] and cph(u["pin_hash"], ident)), None)
        else:
            u = db().execute("SELECT * FROM users WHERE email=?", (ident.lower(),)).fetchone()
            if u and cph(u["password_hash"], pw): found = u
        if found:
            session.clear(); session["user"] = dict(id=found["id"], name=found["name"], role=found["role"], customer_id=found["customer_id"])
            return landing()
        flash("Email/PIN atau kata sandi salah.", "err")
    return render_template("login.html")

@app.route("/logout")
def logout(): session.clear(); return redirect(url_for("login"))

@app.route("/kasir")
@login_required()
def kasir():
    cs = db().execute("SELECT * FROM customers ORDER BY name").fetchall()
    return render_template("kasir.html", customers=cs)

@app.route("/api/products")
@login_required()
def api_products():
    rows = db().execute("SELECT id,barcode,name,unit,sell_price,stock,image FROM products ORDER BY name").fetchall()
    return jsonify([dict(r, image=imgurl(r["image"])) for r in rows])

@app.route("/api/checkout", methods=["POST"])
@login_required()
def api_checkout():
    j = request.get_json(force=True)
    try:
        tid = make_tx(session["user"]["id"], [(i["id"], float(i["qty"])) for i in j["items"]],
                      j.get("discount", 0), j.get("method", "Tunai"), j.get("paid", 0), j.get("customer_id"))
        return jsonify(ok=True, id=tid)
    except ValueError as e:
        return jsonify(ok=False, error=str(e)), 400

@app.route("/struk/<int:tid>")
@login_required(cust=True)
def struk(tid):
    d = db()
    t = d.execute("SELECT t.*,u.name cashier,c.name cust,c.phone cphone FROM transactions t LEFT JOIN users u ON u.id=t.user_id LEFT JOIN customers c ON c.id=t.customer_id WHERE t.id=?", (tid,)).fetchone() or abort(404)
    if session["user"]["role"] == "customer" and t["customer_id"] != session["user"]["customer_id"]: abort(403)
    items = d.execute("SELECT * FROM transaction_items WHERE transaction_id=?", (tid,)).fetchall()
    s = d.execute("SELECT * FROM store_settings WHERE id=1").fetchone()
    L = [s["name"], s["address"], "-"*24, f"{t['invoice_no']}", f"{t['created_at']}", f"Kasir: {t['cashier'] or 'Pesanan online'}", "-"*24]
    for i in items: L.append(f"{i['name']} {i['qty']:g} x {rp(i['price'])} = {rp(i['qty']*i['price'])}")
    L += ["-"*24, f"Subtotal: {rp(t['subtotal'])}", f"Diskon: {rp(t['discount'])}", f"TOTAL: {rp(t['total'])}",
          f"Bayar ({t['method']}): {rp(t['paid'])}", f"Kembali: {rp(t['change_amount'])}", "", "Terima kasih!"]
    phone = (t["cphone"] or "").lstrip("+")
    wa = f"https://wa.me/{phone}?text={quote(chr(10).join(L))}"
    return render_template("struk.html", t=t, items=items, wa=wa)

@app.route("/riwayat")
@login_required()
def riwayat():
    day = request.args.get("tgl", date.today().isoformat())
    rows = db().execute("SELECT t.*,u.name cashier FROM transactions t LEFT JOIN users u ON u.id=t.user_id WHERE date(created_at)=? ORDER BY t.id DESC", (day,)).fetchall()
    return render_template("riwayat.html", rows=rows, day=day)

@app.route("/void/<int:tid>", methods=["POST"])
@login_required("owner")
def void(tid):
    d = db(); t = d.execute("SELECT * FROM transactions WHERE id=?", (tid,)).fetchone()
    if t and t["status"] in ("ok", "pesanan"):
        for i in d.execute("SELECT * FROM transaction_items WHERE transaction_id=?", (tid,)):
            d.execute("UPDATE products SET stock=stock+? WHERE id=?", (i["qty"], i["product_id"]))
        if t["method"] == "Kasbon" and t["customer_id"] and t["status"] == "ok":
            d.execute("UPDATE customers SET total_debt=MAX(0,total_debt-?) WHERE id=?", (t["total"] - t["paid"], t["customer_id"]))
        d.execute("UPDATE transactions SET status='void', notif_seen=0 WHERE id=?", (tid,)); d.commit()
        flash("Transaksi dibatalkan, stok dikembalikan.", "ok")
    return redirect(request.referrer or url_for("riwayat"))

def summary(where, args):
    d = db()
    om = d.execute(f"SELECT COALESCE(SUM(total),0) FROM transactions WHERE status='ok' AND {where}", args).fetchone()[0]
    hpp = d.execute(f"SELECT COALESCE(SUM(i.qty*i.cost_price_snapshot),0) FROM transaction_items i JOIN transactions t ON t.id=i.transaction_id WHERE t.status='ok' AND {where.replace('created_at','t.created_at')}", args).fetchone()[0]
    ex = d.execute(f"SELECT COALESCE(SUM(amount),0) FROM expenses WHERE {where}", args).fetchone()[0]
    by = d.execute(f"SELECT method, COALESCE(SUM(paid-change_amount),0) s FROM transactions WHERE status='ok' AND {where} GROUP BY method", args).fetchall()
    return dict(omzet=om, hpp=hpp, exp=ex, laba=om-hpp-ex, by=by)

@app.route("/keuangan")
@login_required()
def keuangan():
    d = db(); today = date.today().isoformat()
    return render_template("keuangan.html", day=summary("date(created_at)=?", (today,)),
        month=summary("strftime('%Y-%m',created_at)=?", (today[:7],)),
        customers=d.execute("SELECT * FROM customers ORDER BY total_debt DESC").fetchall(),
        expenses=d.execute("SELECT * FROM expenses WHERE date(created_at)=? ORDER BY id DESC", (today,)).fetchall())

@app.route("/api/chart")
@login_required("owner")
def api_chart():
    d = db()
    daily = d.execute("SELECT date(created_at) d, SUM(total) s FROM transactions WHERE status='ok' GROUP BY d ORDER BY d DESC LIMIT 14").fetchall()[::-1]
    top = d.execute("SELECT i.name, SUM(i.qty) q FROM transaction_items i JOIN transactions t ON t.id=i.transaction_id WHERE t.status='ok' GROUP BY i.name ORDER BY q DESC LIMIT 5").fetchall()
    return jsonify(daily=[dict(r) for r in daily], top=[dict(r) for r in top])

@app.route("/pengeluaran", methods=["POST"])
@login_required()
def pengeluaran():
    db().execute("INSERT INTO expenses(created_at,note,amount,user_id) VALUES(?,?,?,?)",
                 (now(), request.form["note"], int(request.form["amount"] or 0), session["user"]["id"]))
    db().commit(); return redirect(url_for("keuangan"))

@app.route("/pelanggan", methods=["POST"])
@login_required()
def pelanggan():
    f = request.form
    try:
        cur = db().execute("INSERT INTO customers(name,phone) VALUES(?,?)", (f["name"], f["phone"]))
        if f.get("email") and f.get("password"):
            db().execute("INSERT INTO users(name,email,password_hash,pin_hash,role,customer_id) VALUES(?,?,?,?,?,?)",
                         (f["name"], f["email"].strip().lower(), gph(f["password"]), "", "customer", cur.lastrowid))
        db().commit()
    except sqlite3.IntegrityError:
        db().rollback(); flash("Email sudah terdaftar.", "err")
    return redirect(url_for("keuangan"))

@app.route("/lunasi/<int:cid>", methods=["POST"])
@login_required()
def lunasi(cid):
    c = db().execute("SELECT * FROM customers WHERE id=?", (cid,)).fetchone() or abort(404)
    amt = min(int(request.form.get("amount") or c["total_debt"]), c["total_debt"])
    db().execute("UPDATE customers SET total_debt=total_debt-? WHERE id=?", (amt, cid))
    db().execute("INSERT INTO debt_payments(customer_id,amount,created_at) VALUES(?,?,?)", (cid, amt, now()))
    db().commit(); flash(f"Pembayaran kasbon {rp(amt)} dicatat.", "ok"); return redirect(url_for("keuangan"))

@app.route("/produk")
@login_required("owner")
def produk():
    q = request.args.get("q", "")
    rows = db().execute("SELECT * FROM products WHERE name LIKE ? OR barcode LIKE ? ORDER BY name", (f"%{q}%", f"%{q}%")).fetchall()
    return render_template("produk.html", rows=rows, q=q)

@app.route("/produk/simpan", methods=["POST"])
@login_required("owner")
def produk_simpan():
    f = request.form; v = (f["barcode"] or None, f["name"], f["category"], f["unit"], int(f["cost_price"] or 0), int(f["sell_price"] or 0), float(f["stock"] or 0), float(f["min_stock"] or 0))
    try:
        if f.get("id"):
            db().execute("UPDATE products SET barcode=?,name=?,category=?,unit=?,cost_price=?,sell_price=?,stock=?,min_stock=? WHERE id=?", v + (f["id"],)); pid = f["id"]
        else:
            pid = db().execute("INSERT INTO products(barcode,name,category,unit,cost_price,sell_price,stock,min_stock) VALUES(?,?,?,?,?,?,?,?)", v).lastrowid
        img = None; fl = request.files.get("image_file")
        if fl and fl.filename and fl.filename.lower().rsplit(".", 1)[-1] in ("png", "jpg", "jpeg", "webp"):
            img = f"p{pid}_" + secure_filename(fl.filename); fl.save(os.path.join(UP, img))
        elif f.get("image_url", "").strip().startswith("http"): img = f["image_url"].strip()
        if img: db().execute("UPDATE products SET image=? WHERE id=?", (img, pid))
        db().commit()
    except sqlite3.IntegrityError: flash("Barcode sudah dipakai produk lain.", "err")
    return redirect(url_for("produk"))

@app.route("/produk/hapus/<int:pid>", methods=["POST"])
@login_required("owner")
def produk_hapus(pid):
    db().execute("DELETE FROM products WHERE id=?", (pid,)); db().commit(); return redirect(url_for("produk"))

HEAD = ["barcode", "name", "category", "unit", "cost_price", "sell_price", "stock", "min_stock"]

def send_xlsx(head, rows, name):
    wb = Workbook(); ws = wb.active; ws.append(head)
    for r in rows: ws.append(list(r))
    b = io.BytesIO(); wb.save(b); b.seek(0)
    return send_file(b, as_attachment=True, download_name=name, mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

@app.route("/export/<kind>")
@login_required("owner")
def export(kind):
    d = db()
    if kind == "stok":
        return send_xlsx(HEAD, [tuple(r) for r in d.execute(f"SELECT {','.join(HEAD)} FROM products")], "stok.xlsx")
    if kind == "penjualan":
        h = ["invoice_no", "created_at", "method", "subtotal", "discount", "total", "status"]
        return send_xlsx(h, [tuple(r) for r in d.execute(f"SELECT {','.join(h)} FROM transactions ORDER BY id DESC")], "penjualan.xlsx")
    if kind == "kasbon":
        return send_xlsx(["pelanggan", "telepon", "total_debt"], [tuple(r) for r in d.execute("SELECT name,phone,total_debt FROM customers")], "kasbon.xlsx")
    if kind == "pengeluaran":
        return send_xlsx(["tanggal", "keterangan", "jumlah"], [tuple(r) for r in d.execute("SELECT created_at,note,amount FROM expenses")], "pengeluaran.xlsx")
    if kind == "template":
        return send_xlsx(HEAD, [("8990001", "Contoh Barang", "Umum", "pcs", 1000, 1500, 10, 2)], "template_produk.xlsx")
    abort(404)

@app.route("/import", methods=["POST"])
@login_required("owner")
def import_xlsx():
    f = request.files.get("file")
    if not f or not f.filename.endswith(".xlsx"): flash("Pilih file .xlsx.", "err"); return redirect(url_for("produk"))
    ws = load_workbook(f, read_only=True).active; n = 0
    for r in list(ws.iter_rows(values_only=True))[1:]:
        if not r or not r[1]: continue
        bc, name, cat, unit, cost, sell, st, mn = (list(r) + [None] * 8)[:8]
        bc = str(bc) if bc else None
        ex = db().execute("SELECT id FROM products WHERE barcode=?", (bc,)).fetchone() if bc else None
        vals = (name, cat or "Umum", unit or "pcs", int(cost or 0), int(sell or 0), float(st or 0), float(mn or 0))
        if ex: db().execute("UPDATE products SET name=?,category=?,unit=?,cost_price=?,sell_price=?,stock=?,min_stock=? WHERE id=?", vals + (ex["id"],))
        else: db().execute("INSERT INTO products(name,category,unit,cost_price,sell_price,stock,min_stock,barcode) VALUES(?,?,?,?,?,?,?,?)", vals + (bc,))
        n += 1
    db().commit(); flash(f"{n} baris produk diimpor.", "ok"); return redirect(url_for("produk"))

@app.route("/pengaturan", methods=["GET", "POST"])
@login_required("owner")
def pengaturan():
    if request.method == "POST":
        f = request.form
        db().execute("UPDATE store_settings SET name=?,address=?,whatsapp=? WHERE id=1", (f["name"], f["address"], f["whatsapp"]))
        lg = request.files.get("logo")
        if lg and lg.filename and lg.filename.lower().rsplit(".", 1)[-1] in ("png", "jpg", "jpeg", "webp"):
            fn = "logo_" + secure_filename(lg.filename); lg.save(os.path.join(UP, fn))
            db().execute("UPDATE store_settings SET logo=? WHERE id=1", (fn,))
        db().commit(); flash("Pengaturan disimpan.", "ok")
    return render_template("pengaturan.html")

PROMO = {"HEMAT5": ("pct", 5, 0), "UMKM10": ("rp", 10000, 100000)}

def promo_disc(code, sub):
    code = (code or "").strip().upper()
    if not code: return 0
    if code not in PROMO: raise ValueError("Kode promo tidak valid")
    t, v, mn = PROMO[code]
    if sub < mn: raise ValueError(f"Kode {code} berlaku untuk belanja minimal {rp(mn)}")
    return int(sub * v / 100) if t == "pct" else min(v, int(sub))

@app.route("/akun")
@login_required("customer")
def akun():
    u = session["user"]; d = db()
    c = d.execute("SELECT * FROM customers WHERE id=?", (u["customer_id"],)).fetchone() or abort(404)
    tx = d.execute("SELECT * FROM transactions WHERE customer_id=? ORDER BY id DESC LIMIT 20", (c["id"],)).fetchall()
    pr = [dict(r, image=imgurl(r["image"])) for r in d.execute("SELECT id,name,unit,sell_price,stock,image FROM products ORDER BY category,name")]
    return render_template("akun.html", c=c, tx=tx, products=pr, promo=PROMO)

@app.route("/api/pesan", methods=["POST"])
@login_required("customer")
def api_pesan():
    j = request.get_json(force=True); u = session["user"]
    try:
        items = [(i["id"], float(i["qty"])) for i in j["items"]]
        if j.get("method") not in ("Tunai", "QRIS", "Transfer", "Kasbon"): raise ValueError("Pilih metode pembayaran")
        sub = 0
        for pid, q in items:
            p = db().execute("SELECT sell_price FROM products WHERE id=?", (pid,)).fetchone()
            if not p: raise ValueError("Produk tidak valid")
            sub += p["sell_price"] * q
        tid = make_tx(None, items, promo_disc(j.get("promo"), sub), j["method"], 0, u["customer_id"], pending=True)
        return jsonify(ok=True, id=tid)
    except (ValueError, KeyError) as e:
        return jsonify(ok=False, error=str(e) or "Data pesanan tidak valid"), 400

@app.route("/konfirmasi/<int:tid>", methods=["POST"])
@login_required("owner")
def konfirmasi(tid):
    d = db(); t = d.execute("SELECT * FROM transactions WHERE id=?", (tid,)).fetchone()
    if t and t["status"] == "pesanan":
        paid = t["total"]
        if t["method"] == "Kasbon":
            d.execute("UPDATE customers SET total_debt=total_debt+? WHERE id=?", (t["total"], t["customer_id"])); paid = 0
        d.execute("UPDATE transactions SET status='ok', notif_seen=0, paid=?, user_id=? WHERE id=?", (paid, session["user"]["id"], tid)); d.commit()
        flash("Pesanan dikonfirmasi.", "ok")
    return redirect(request.referrer or url_for("riwayat"))

@app.route("/daftar", methods=["GET", "POST"])
def daftar():
    if request.method == "POST":
        f = request.form
        try:
            cur = db().execute("INSERT INTO customers(name,phone) VALUES(?,?)", (f["name"], f["phone"]))
            db().execute("INSERT INTO users(name,email,password_hash,pin_hash,role,customer_id) VALUES(?,?,?,?,?,?)",
                         (f["name"], f["email"].strip().lower(), gph(f["password"]), "", "customer", cur.lastrowid))
            db().commit(); flash("Akun dibuat. Silakan masuk.", "ok"); return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            db().rollback(); flash("Email sudah terdaftar.", "err")
    return render_template("daftar.html")

@app.route("/api/notif")
@login_required(cust=True)
def api_notif():
    u = session["user"]; d = db()
    if u["role"] == "customer":
        rows = d.execute("SELECT id,invoice_no,status FROM transactions WHERE customer_id=? AND online=1 AND status IN ('ok','void') AND notif_seen=0", (u["customer_id"],)).fetchall()
        return jsonify(items=[dict(id=r["id"], invoice=r["invoice_no"], status=r["status"]) for r in rows])
    rows = d.execute("SELECT t.id,t.invoice_no,t.total,t.method,t.paid_claim,c.name FROM transactions t LEFT JOIN customers c ON c.id=t.customer_id WHERE t.status='pesanan' ORDER BY t.id").fetchall()
    return jsonify(pending=[dict(id=r["id"], invoice=r["invoice_no"], total=r["total"], method=r["method"], claim=bool(r["paid_claim"]), name=r["name"] or "Pembeli") for r in rows])

@app.route("/api/notif/seen", methods=["POST"])
@login_required("customer")
def notif_seen():
    for i in (request.get_json(silent=True) or {}).get("ids", []):
        db().execute("UPDATE transactions SET notif_seen=1 WHERE id=? AND customer_id=?", (int(i), session["user"]["customer_id"]))
    db().commit(); return jsonify(ok=True)

@app.route("/bayar/<int:tid>", methods=["POST"])
@login_required("customer")
def bayar(tid):
    r = db().execute("UPDATE transactions SET paid_claim=1 WHERE id=? AND customer_id=? AND status='pesanan' AND method!='Kasbon'", (tid, session["user"]["customer_id"]))
    db().commit()
    flash("Terima kasih! Kasir akan segera memverifikasi pembayaran Anda." if r.rowcount else "Pesanan ini tidak dapat diubah.", "ok" if r.rowcount else "err")
    return redirect(url_for("struk", tid=tid))

@app.route("/banner/tambah", methods=["POST"])
@login_required("owner")
def banner_tambah():
    f = request.form; theme = f.get("theme") if f.get("theme") in ("gold", "navy", "green", "wine") else "gold"
    cur = db().execute("INSERT INTO banners(title,subtitle,code,theme) VALUES(?,?,?,?)", (f["title"], f.get("subtitle", ""), f.get("code", "").strip().upper(), theme))
    fl = request.files.get("image")
    if fl and fl.filename and fl.filename.lower().rsplit(".", 1)[-1] in ("png", "jpg", "jpeg", "webp"):
        img = f"b{cur.lastrowid}_" + secure_filename(fl.filename); fl.save(os.path.join(UP, img))
        db().execute("UPDATE banners SET image=? WHERE id=?", (img, cur.lastrowid))
    db().commit(); flash("Banner ditambahkan.", "ok"); return redirect(url_for("pengaturan"))

@app.route("/banner/hapus/<int:bid>", methods=["POST"])
@login_required("owner")
def banner_hapus(bid):
    db().execute("DELETE FROM banners WHERE id=?", (bid,)); db().commit(); return redirect(url_for("pengaturan"))

init_db()
if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
