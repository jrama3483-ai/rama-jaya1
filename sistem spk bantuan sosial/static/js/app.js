/* JS ringan: tabel interaktif (cari/filter/sort/paginasi), konfirmasi hapus, auto-dismiss alert */
(function () {
  "use strict";

  function cellValue(cell) {
    return cell.dataset.v !== undefined ? cell.dataset.v : cell.textContent.trim();
  }

  function initTable(wrap) {
    const table = wrap.querySelector("table");
    const tbody = table.tBodies[0];
    const rows = Array.from(tbody.rows).filter(r => !r.classList.contains("dt-empty"));
    const pageSize = parseInt(wrap.dataset.pageSize || "15", 10);
    const search = wrap.querySelector("[data-dt-search]");
    const filters = Array.from(wrap.querySelectorAll("[data-dt-filter]"));
    const info = wrap.querySelector("[data-dt-info]");
    const pager = wrap.querySelector("[data-dt-pager]");
    const emptyRow = tbody.querySelector(".dt-empty");
    const state = { q: "", sortCol: null, dir: 1, page: 1 };

    function visibleRows() {
      let list = rows.filter(r => {
        if (state.q && !r.textContent.toLowerCase().includes(state.q)) return false;
        return filters.every(f => {
          if (!f.value) return true;
          return cellValue(r.cells[parseInt(f.dataset.col, 10)]) === f.value;
        });
      });
      if (state.sortCol !== null) {
        const th = table.tHead.rows[0].cells[state.sortCol];
        const num = th.dataset.sort === "num";
        list = list.slice().sort((a, b) => {
          let x = cellValue(a.cells[state.sortCol]), y = cellValue(b.cells[state.sortCol]);
          if (num) {
            x = x === "" || x === "-" ? Infinity : parseFloat(x);
            y = y === "" || y === "-" ? Infinity : parseFloat(y);
            return (x === y ? 0 : x < y ? -1 : 1) * state.dir;
          }
          return x.localeCompare(y, "id") * state.dir;
        });
      }
      return list;
    }

    function render() {
      const list = visibleRows();
      const pages = Math.max(1, Math.ceil(list.length / pageSize));
      state.page = Math.min(state.page, pages);
      const start = (state.page - 1) * pageSize;
      rows.forEach(r => (r.style.display = "none"));
      list.slice(start, start + pageSize).forEach(r => { r.style.display = ""; tbody.appendChild(r); });
      if (emptyRow) emptyRow.style.display = list.length ? "none" : "";
      if (info) info.textContent = list.length
        ? `Menampilkan ${start + 1}-${Math.min(start + pageSize, list.length)} dari ${list.length} data`
        : "Tidak ada data yang cocok";
      if (pager) {
        pager.innerHTML = "";
        const add = (label, p, disabled, active) => {
          const li = document.createElement("li");
          li.className = "page-item" + (disabled ? " disabled" : "") + (active ? " active" : "");
          const a = document.createElement("a");
          a.className = "page-link"; a.href = "#"; a.textContent = label;
          a.addEventListener("click", e => { e.preventDefault(); if (!disabled) { state.page = p; render(); } });
          li.appendChild(a); pager.appendChild(li);
        };
        add("‹", state.page - 1, state.page === 1);
        const lo = Math.max(1, state.page - 2), hi = Math.min(pages, state.page + 2);
        for (let p = lo; p <= hi; p++) add(String(p), p, false, p === state.page);
        add("›", state.page + 1, state.page === pages);
      }
    }

    if (search) search.addEventListener("input", () => { state.q = search.value.trim().toLowerCase(); state.page = 1; render(); });
    filters.forEach(f => f.addEventListener("change", () => { state.page = 1; render(); }));
    Array.from(table.tHead.rows[0].cells).forEach((th, i) => {
      if (!th.dataset.sort) return;
      th.addEventListener("click", () => {
        state.dir = state.sortCol === i ? -state.dir : 1;
        state.sortCol = i;
        table.tHead.querySelectorAll("th").forEach(t => t.classList.remove("asc", "desc"));
        th.classList.add(state.dir === 1 ? "asc" : "desc");
        render();
      });
    });
    render();
  }

  document.querySelectorAll("[data-datatable]").forEach(initTable);

  /* Konfirmasi untuk form berbahaya (hapus, dll.) */
  const modalEl = document.getElementById("confirmModal");
  if (modalEl && window.bootstrap) {
    const modal = new bootstrap.Modal(modalEl);
    let pending = null;
    document.querySelectorAll("form[data-confirm]").forEach(f => {
      f.addEventListener("submit", e => {
        if (f.dataset.confirmed) return;
        e.preventDefault();
        pending = f;
        modalEl.querySelector("[data-confirm-text]").textContent = f.dataset.confirm;
        modal.show();
      });
    });
    modalEl.querySelector("[data-confirm-ok]").addEventListener("click", () => {
      if (pending) { pending.dataset.confirmed = "1"; pending.submit(); }
    });
  }

  /* Alert sukses hilang otomatis */
  document.querySelectorAll(".alert-success[data-autoclose]").forEach(a =>
    setTimeout(() => window.bootstrap && bootstrap.Alert.getOrCreateInstance(a).close(), 5000));

  /* Tampilkan/sembunyikan password */
  document.querySelectorAll("[data-toggle-password]").forEach(btn =>
    btn.addEventListener("click", () => {
      const input = document.querySelector(btn.dataset.togglePassword);
      input.type = input.type === "password" ? "text" : "password";
    }));

  /* Total bobot langsung (halaman konfigurasi kriteria) */
  const wInputs = document.querySelectorAll("[data-weight-input]");
  const wTotal = document.getElementById("weightTotal");
  if (wInputs.length && wTotal) {
    const upd = () => {
      let sum = 0;
      wInputs.forEach(i => (sum += parseFloat((i.value || "0").replace(",", ".")) || 0));
      wTotal.textContent = sum.toFixed(2).replace(/\.00$/, "") + "%";
      wTotal.className = "weight-total fw-bold " + (Math.abs(sum - 100) < 0.01 ? "ok" : "warn");
      const hint = document.getElementById("weightHint");
      if (hint) hint.textContent = Math.abs(sum - 100) < 0.01 ? "Total sudah 100%."
        : "Total bukan 100% — bobot akan dinormalisasi otomatis saat disimpan.";
    };
    wInputs.forEach(i => i.addEventListener("input", upd));
    upd();
  }
})();
