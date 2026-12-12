"""Aplikasi web SPK Seleksi Kelayakan Penerima Bansos (Flask).

Jalankan:  python app.py   ->   http://127.0.0.1:5000
"""
import functools
import hmac
import secrets
import time

from flask import (Flask, Response, abort, flash, g, redirect, render_template, request,
                   session, url_for)
from werkzeug.security import check_password_hash

from config import Config
from database import repository as repo
from database.db import close_db, init_db
from rules.criteria import CRITERIA, OPTIONS
from rules.validation import validate_candidate
from services import io_service, reports
from services.processing import ProcessingError, run_selection
from services.quota import STATUS_LABEL
from services.utils import rupiah
from spk_methods import METHODS, ahp

_login_attempts = {}   # ip -> (jumlah_gagal, waktu_mulai)


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)
    app.teardown_appcontext(close_db)
    init_db(app)
    register_hooks(app)
    register_routes(app)
    register_cli(app)
    return app


# ============================================================ hooks & util
def login_required(view):
    @functools.wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            flash("Silakan login terlebih dahulu.", "warning")
            return redirect(url_for("login", next=request.full_path if request.method == "GET" else None))
        return view(*args, **kwargs)
    return wrapped


def register_hooks(app):
    @app.before_request
    def load_user():
        uid = session.get("uid")
        g.user = repo.get_user(uid) if uid else None

    @app.before_request
    def csrf_protect():
        if request.method == "POST":
            sent = request.form.get("csrf_token", "")
            expected = session.get("csrf_token", "")
            if not expected or not hmac.compare_digest(sent, expected):
                abort(400, "Token keamanan (CSRF) tidak valid atau kedaluwarsa. Muat ulang halaman.")

    @app.after_request
    def security_headers(resp):
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        resp.headers.setdefault("Referrer-Policy", "same-origin")
        return resp

    @app.context_processor
    def inject_globals():
        if "csrf_token" not in session:
            session["csrf_token"] = secrets.token_hex(16)
        ctx = dict(csrf_token=session["csrf_token"], app_name=app.config["APP_NAME"],
                   app_subtitle=app.config["APP_SUBTITLE"], status_label=STATUS_LABEL,
                   methods=METHODS)
        if g.get("user"):
            ctx["periode"] = repo.get_setting("periode", app.config["DEFAULT_PERIODE"])
            ctx["active_method"] = repo.get_setting("method", "SAW")
        return ctx

    app.jinja_env.filters["rupiah"] = rupiah

    def ratio_text(v):
        """Tampilkan nilai AHP: >=1 sebagai angka, <1 sebagai pecahan 1/x."""
        return f"{v:.4g}" if v >= 1 else "1/" + f"{1 / v:.4g}"
    app.jinja_env.filters["ratio_text"] = ratio_text

    @app.errorhandler(400)
    @app.errorhandler(404)
    @app.errorhandler(413)
    def handle_error(err):
        msg = {404: "Halaman tidak ditemukan.", 413: "Ukuran file melebihi batas 5 MB."}.get(
            err.code, getattr(err, "description", "Permintaan tidak valid."))
        return render_template("error.html", code=err.code, message=msg), err.code


def register_cli(app):
    @app.cli.command("reset-db")
    def reset_db():
        """Hapus database lalu isi ulang dengan seed data."""
        import os
        path = app.config["DATABASE"]
        if os.path.exists(path):
            os.remove(path)
        init_db(app)
        print("Database direset dan seed data dimuat ulang.")


def _int_param(name, default=None):
    try:
        return int(request.args.get(name, ""))
    except ValueError:
        return default


# ================================================================== routes
def register_routes(app):
    # ----------------------------------------------------------- auth
    @app.route("/login", methods=["GET", "POST"])
    def login():
        if g.user:
            return redirect(url_for("dashboard"))
        error = None
        if request.method == "POST":
            ip = request.remote_addr or "?"
            fails, since = _login_attempts.get(ip, (0, time.time()))
            if time.time() - since > app.config["LOGIN_LOCK_SECONDS"]:
                fails, since = 0, time.time()
            login_id = request.form.get("login", "").strip()
            password = request.form.get("password", "")
            if fails >= app.config["LOGIN_MAX_ATTEMPTS"]:
                error = "Terlalu banyak percobaan login gagal. Coba lagi beberapa menit lagi."
            elif not login_id or not password:
                error = "Username/email dan password wajib diisi."
            else:
                user = repo.get_user_by_login(login_id)
                if user and check_password_hash(user["password_hash"], password):
                    _login_attempts.pop(ip, None)
                    session.clear()
                    session["uid"] = user["id"]
                    session["csrf_token"] = secrets.token_hex(16)
                    session.permanent = True
                    nxt = request.args.get("next", "")
                    if not nxt.startswith("/") or nxt.startswith("//"):
                        nxt = url_for("dashboard")
                    return redirect(nxt)
                _login_attempts[ip] = (fails + 1, since)
                left = app.config["LOGIN_MAX_ATTEMPTS"] - (fails + 1)
                error = f"Username/email atau password salah. Sisa percobaan: {max(left, 0)}."
        return render_template("login.html", error=error)

    @app.route("/logout", methods=["POST"])
    def logout():
        session.clear()
        flash("Anda telah keluar.", "info")
        return redirect(url_for("login"))

    @app.route("/")
    def index():
        return redirect(url_for("dashboard"))

    # ------------------------------------------------------ dashboard
    @app.route("/dashboard")
    @login_required
    def dashboard():
        cands = repo.list_candidates()
        run = repo.get_latest_run()
        results = repo.get_results(run["id"]) if run else []

        desil_counts = [0] * 10
        bins = [("< 0,5 jt", 0, 500_000), ("0,5-1 jt", 500_000, 1_000_000),
                ("1-2 jt", 1_000_000, 2_000_000), ("2-3 jt", 2_000_000, 3_000_000),
                ("3-5 jt", 3_000_000, 5_000_000), ("> 5 jt", 5_000_000, float("inf"))]
        income_counts = [0] * len(bins)
        for c in cands:
            desil_counts[c["desil"] - 1] += 1
            for i, (_, lo, hi) in enumerate(bins):
                if lo <= c["pendapatan"] < hi:
                    income_counts[i] += 1
                    break
        top10 = [r for r in results if r["rank"] is not None][:10]
        charts = dict(
            status=[run["recommended"], run["reserve"], run["failed"]] if run else [0, 0, 0],
            desil=desil_counts,
            income_labels=[b[0] for b in bins], income=income_counts,
            top_labels=[r["nama"] for r in top10], top_scores=[round(r["score"], 4) for r in top10])
        quota_total = run["quota_total"] if run else 0
        return render_template(
            "dashboard.html", total=len(cands), run=run, charts=charts,
            recent_runs=repo.list_runs(5), stale=repo.data_changed_since(run),
            quota_used=run["recommended"] if run else 0, quota_total=quota_total,
            quota_pct=round(100 * run["recommended"] / quota_total) if run and quota_total else 0)

    # ----------------------------------------------------- kandidat
    @app.route("/kandidat")
    @login_required
    def candidates():
        cands = repo.list_candidates()
        # status terakhir per calon dari perhitungan terakhir (bila ada)
        run = repo.get_latest_run()
        status_map = {}
        if run:
            for r in repo.get_results(run["id"]):
                status_map[r["candidate_id"]] = r["status"]
        return render_template("candidates.html", cands=cands, status_map=status_map,
                               wilayah=repo.list_wilayah(), has_run=bool(run))

    def _form_candidate(cid=None):
        cand = repo.get_candidate(cid) if cid else None
        if cid and not cand:
            abort(404)
        errors, values = {}, dict(cand) if cand else {}
        if request.method == "POST":
            values = {k: request.form.get(k, "") for k in repo.CAND_FIELDS}
            clean, errors = validate_candidate(values)
            if not errors:
                other = repo.get_candidate_by_nik(clean["nik"])
                if other and other["id"] != cid:
                    errors["nik"] = f"NIK sudah terdaftar atas nama {other['nama']}."
            if not errors:
                if cid:
                    repo.update_candidate(cid, clean)
                    flash("Data calon penerima berhasil diperbarui.", "success")
                else:
                    repo.insert_candidate(clean)
                    flash("Data calon penerima berhasil ditambahkan.", "success")
                return redirect(url_for("candidates"))
            flash("Data belum valid. Periksa isian yang bertanda merah.", "danger")
        return render_template("candidate_form.html", cand=cand, values=values, errors=errors,
                               options=OPTIONS, wilayah=[w for w, _ in repo.list_wilayah()])

    @app.route("/kandidat/tambah", methods=["GET", "POST"])
    @login_required
    def candidate_add():
        return _form_candidate()

    @app.route("/kandidat/<int:cid>/edit", methods=["GET", "POST"])
    @login_required
    def candidate_edit(cid):
        return _form_candidate(cid)

    @app.route("/kandidat/<int:cid>/hapus", methods=["POST"])
    @login_required
    def candidate_delete(cid):
        cand = repo.get_candidate(cid)
        if not cand:
            abort(404)
        repo.delete_candidate(cid)
        flash(f"Data {cand['nama']} telah dihapus.", "success")
        return redirect(url_for("candidates"))

    @app.route("/kandidat/impor", methods=["GET", "POST"])
    @login_required
    def candidate_import():
        report = None
        if request.method == "POST":
            f = request.files.get("file")
            if not f or not f.filename:
                flash("Pilih file CSV atau Excel terlebih dahulu.", "warning")
            else:
                try:
                    report = io_service.import_candidates(f.filename, f.read())
                    if report["inserted"] + report["updated"]:
                        flash(f"Impor selesai: {report['inserted']} data baru, "
                              f"{report['updated']} diperbarui.", "success")
                    if report["failed"]:
                        flash(f"{len(report['failed'])} baris gagal divalidasi (lihat rincian).", "warning")
                except io_service.ImportError_ as exc:
                    flash(str(exc), "danger")
        return render_template("import.html", report=report)

    @app.route("/kandidat/template.<fmt>")
    @login_required
    def candidate_template(fmt):
        if fmt == "csv":
            return _download(io_service.template_csv(), "template_calon_penerima.csv", "text/csv")
        if fmt == "xlsx":
            return _download(io_service.template_xlsx(), "template_calon_penerima.xlsx", _XLSX)
        abort(404)

    @app.route("/kandidat/ekspor.<fmt>")
    @login_required
    def candidate_export(fmt):
        header, rows = io_service.candidates_rows()
        if fmt == "csv":
            return _download(io_service.rows_to_csv(header, rows), "data_calon_penerima.csv", "text/csv")
        if fmt == "xlsx":
            return _download(io_service.rows_to_xlsx(header, rows, "Calon Penerima", text_cols=("A",)),
                             "data_calon_penerima.xlsx", _XLSX)
        abort(404)

    # -------------------------------------------------- konfigurasi
    @app.route("/konfigurasi")
    @login_required
    def config_page():
        tab = request.args.get("tab", "hardrule")
        if tab not in ("hardrule", "kuota", "kriteria", "ahp"):
            tab = "hardrule"
        matrix = repo.get_setting("ahp_matrix")
        names = [c["label"] for c in CRITERIA]
        return render_template(
            "config.html", tab=tab, rules=repo.get_hard_rules(), criteria=repo.get_criteria(),
            quota_mode=repo.get_setting("quota_mode", "global"),
            quota_total=repo.get_setting("quota_total", 0),
            quota_wilayah=repo.get_setting("quota_wilayah", {}), wilayah=repo.list_wilayah(),
            ahp_matrix=matrix, ahp_info=ahp.analyze(matrix), names=names,
            periode=repo.get_setting("periode", ""))

    @app.route("/konfigurasi/hard-rule", methods=["POST"])
    @login_required
    def save_hard_rule():
        rules, items, errs = repo.get_hard_rules(), {}, []
        for key, r in rules.items():
            enabled = request.form.get(f"enabled_{key}") == "on"
            if r["kind"] == "number":
                raw = request.form.get(f"value_{key}", "").strip().replace(".", "").replace(",", ".")
                try:
                    val = float(raw)
                    if val < 0:
                        raise ValueError
                except ValueError:
                    errs.append(f"Nilai '{r['label']}' harus berupa angka >= 0.")
                    continue
                raw = str(int(val)) if val == int(val) else str(val)
            else:
                chosen = [v for v in request.form.getlist(f"value_{key}") if v in r["options"]]
                raw = ",".join(chosen)
            items[key] = (enabled, raw)
        if errs:
            for e in errs:
                flash(e, "danger")
        else:
            repo.save_hard_rules(items)
            flash("Konfigurasi hard rule disimpan. Jalankan ulang perhitungan agar berlaku.", "success")
        return redirect(url_for("config_page", tab="hardrule"))

    @app.route("/konfigurasi/kuota", methods=["POST"])
    @login_required
    def save_quota():
        mode = request.form.get("quota_mode", "global")
        if mode not in ("global", "wilayah"):
            mode = "global"
        try:
            total = int(request.form.get("quota_total", "0"))
            if total < 0:
                raise ValueError
        except ValueError:
            flash("Jumlah kuota harus bilangan bulat >= 0.", "danger")
            return redirect(url_for("config_page", tab="kuota"))
        per = {}
        for name, q in zip(request.form.getlist("w_name"), request.form.getlist("w_quota")):
            try:
                per[name] = max(0, int(q or 0))
            except ValueError:
                flash(f"Kuota wilayah '{name}' harus bilangan bulat.", "danger")
                return redirect(url_for("config_page", tab="kuota"))
        periode = request.form.get("periode", "").strip()
        repo.set_setting("quota_mode", mode)
        repo.set_setting("quota_total", total)
        repo.set_setting("quota_wilayah", per)
        if periode:
            repo.set_setting("periode", periode[:60])
        flash("Pengaturan kuota disimpan.", "success")
        return redirect(url_for("config_page", tab="kuota"))

    @app.route("/konfigurasi/kriteria", methods=["POST"])
    @login_required
    def save_criteria():
        raw_w, types = {}, {}
        for c in CRITERIA:
            try:
                w = float(request.form.get(f"w_{c['key']}", "").replace(",", "."))
                if w < 0:
                    raise ValueError
            except ValueError:
                flash(f"Bobot '{c['label']}' harus angka >= 0.", "danger")
                return redirect(url_for("config_page", tab="kriteria"))
            raw_w[c["key"]] = w
            t = request.form.get(f"t_{c['key']}", c["type"])
            types[c["key"]] = t if t in ("benefit", "cost") else c["type"]
        total = sum(raw_w.values())
        if total <= 0:
            flash("Total bobot harus lebih dari 0.", "danger")
            return redirect(url_for("config_page", tab="kriteria"))
        repo.save_criteria({k: v / total for k, v in raw_w.items()}, types)
        if abs(total - 100) > 0.01 and abs(total - 1) > 0.0001:
            flash(f"Total bobot input {total:g} otomatis dinormalisasi menjadi 100%.", "info")
        flash("Bobot & sifat kriteria disimpan.", "success")
        return redirect(url_for("config_page", tab="kriteria"))

    @app.route("/konfigurasi/ahp", methods=["POST"])
    @login_required
    def save_ahp():
        n = len(CRITERIA)
        upper = {}
        for i in range(n):
            for j in range(i + 1, n):
                try:
                    upper[(i, j)] = ahp.parse_ratio(request.form.get(f"a_{i}_{j}", "1"))
                except (ValueError, ZeroDivisionError):
                    flash(f"Nilai {CRITERIA[i]['label']} vs {CRITERIA[j]['label']} tidak valid "
                          "(gunakan 1/9 sampai 9, contoh: 3 atau 1/3).", "danger")
                    return redirect(url_for("config_page", tab="ahp"))
        matrix = ahp.build_full_matrix(upper)
        repo.set_setting("ahp_matrix", matrix)
        info = ahp.analyze(matrix)
        if request.form.get("action") == "apply":
            if not info["consistent"]:
                flash(f"CR = {info['cr']:.3f} > 0,1: bobot AHP belum dapat diterapkan.", "danger")
            else:
                repo.save_criteria({c["key"]: w for c, w in zip(CRITERIA, info["weights"])},
                                   {c["key"]: x["type"] for c, x in zip(CRITERIA, repo.get_criteria())})
                flash("Bobot hasil AHP diterapkan ke bobot kriteria.", "success")
        elif info["consistent"]:
            flash(f"Matriks disimpan. CR = {info['cr']:.3f} (konsisten, <= 0,1).", "success")
        else:
            flash(f"Matriks disimpan, tetapi CR = {info['cr']:.3f} > 0,1 (tidak konsisten). "
                  "Revisi perbandingan agar metode AHP dapat dipakai.", "warning")
        return redirect(url_for("config_page", tab="ahp"))

    # ---------------------------------------------- proses & hasil
    @app.route("/proses", methods=["GET", "POST"])
    @login_required
    def process():
        if request.method == "POST":
            method = request.form.get("method", "")
            try:
                if method in METHODS:
                    repo.set_setting("method", method)
                run_id, info = run_selection(method, g.user["full_name"], request.form.get("note", "")[:200])
            except ProcessingError as exc:
                flash(str(exc), "danger")
                return redirect(url_for("process"))
            flash(f"Perhitungan {method} selesai: {info['recommended']} lolos kuota, "
                  f"{info['reserve']} cadangan, {info['failed']} gugur hard rule.", "success")
            return redirect(url_for("results", run=run_id))
        rules = repo.get_hard_rules()
        ahp_info = ahp.analyze(repo.get_setting("ahp_matrix"))
        return render_template(
            "process.html", total=repo.count_candidates(),
            rules_active=[r for r in rules.values() if r["enabled"]],
            quota_mode=repo.get_setting("quota_mode"), quota_total=repo.get_setting("quota_total"),
            quota_wilayah=repo.get_setting("quota_wilayah", {}), ahp_info=ahp_info,
            criteria=repo.get_criteria(), current=repo.get_setting("method", "SAW"))

    def _selected_run():
        rid = _int_param("run")
        run = repo.get_run(rid) if rid else repo.get_latest_run()
        return run

    @app.route("/hasil")
    @login_required
    def results():
        run = _selected_run()
        if not run:
            return render_template("results.html", run=None)
        res = repo.get_results(run["id"])
        return render_template("results.html", run=run, results=res,
                               stale=repo.data_changed_since(run) and run["id"] == repo.get_latest_run()["id"],
                               wilayah=sorted({r["wilayah"] for r in res}))

    @app.route("/hasil/ekspor.<fmt>")
    @login_required
    def results_export(fmt):
        run = _selected_run()
        if not run:
            abort(404)
        res = repo.get_results(run["id"])
        base = f"hasil_seleksi_{run['method']}_{run['id']}"
        if fmt == "csv":
            return _download(reports.results_csv(res), base + ".csv", "text/csv")
        if fmt == "xlsx":
            return _download(reports.results_xlsx(res), base + ".xlsx", _XLSX)
        if fmt == "pdf":
            return _download(reports.results_pdf(run, res), base + ".pdf", "application/pdf")
        abort(404)

    @app.route("/hasil/cetak")
    @login_required
    def results_print():
        run = _selected_run()
        if not run:
            abort(404)
        import json
        return render_template("print_report.html", run=run, results=repo.get_results(run["id"]),
                               cfg=json.loads(run["config_json"]))

    @app.route("/riwayat")
    @login_required
    def history():
        return render_template("history.html", runs=repo.list_runs())


_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _download(data, filename, mimetype):
    return Response(data, mimetype=mimetype,
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})


app = create_app()

if __name__ == "__main__":
    import os
    import threading
    import webbrowser

    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", 5000))
    # Buka browser otomatis 1,5 detik setelah server siap
    threading.Timer(1.5, lambda: webbrowser.open(f"http://{host}:{port}")).start()
    app.run(host=host, port=port, debug=os.environ.get("FLASK_DEBUG", "0") == "1")