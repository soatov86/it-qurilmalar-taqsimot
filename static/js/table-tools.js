/* Jadval qidiruv + sahifalash.
   Ishlatish: initDataTable('xodimlar', 10)
   Kerakli elementlar: #table-xodimlar, #search-xodimlar (ixtiyoriy), #count-xodimlar (ixtiyoriy)

   Ikki rejim:
   1) Server rejimi — <table data-server="1" data-total data-page data-per>:
      filtr/sahifa o'zgarganda serverdan faqat joriy sahifa olinadi
      (URL parametrlari: page, per, f0..fN — ustun filtrlari, q — umumiy qidiruv).
      Katta hajmdagi ma'lumotda ham sahifa tez ochiladi.
   2) Oddiy rejim — barcha qatorlar sahifada, filtr/sahifalash brauzerda (kichik jadvallar). */
(function () {
    "use strict";
    var state = {};
    var ICON_PREV = '<svg class="i" aria-hidden="true"><use href="#i-chevron-left"/></svg>';
    var ICON_NEXT = '<svg class="i" aria-hidden="true"><use href="#i-chevron-right"/></svg>';
    var ICON_FIRST = '<svg class="i" aria-hidden="true"><use href="#i-chevrons-left"/></svg>';
    var ICON_LAST = '<svg class="i" aria-hidden="true"><use href="#i-chevrons-right"/></svg>';
    // Tarjima (base.html dagi window.t); bo'lmasa — o'zbekcha matn
    function T(s) {
        if (typeof window.t === "function") return window.t.apply(null, arguments);
        var out = s;
        for (var i = 1; i < arguments.length; i++) out = out.split("{" + (i - 1) + "}").join(arguments[i]);
        return out;
    }

    function pageWindow(cur, total) {
        if (total <= 7) {
            var all = [];
            for (var i = 1; i <= total; i++) all.push(i);
            return all;
        }
        var start = Math.max(1, cur - 2);
        var end = Math.min(total, start + 6);
        start = Math.max(1, end - 6);
        var pages = [];
        for (var j = start; j <= end; j++) pages.push(j);
        return pages;
    }

    // ---------- Pastki paginatsiya paneli (ikkala rejim uchun umumiy) ----------
    function renderBar(name, page, totalPages, from, to, count) {
        var countEl = document.getElementById("count-" + name);
        if (countEl) countEl.textContent = T("{0} ta", count);

        var bar = document.getElementById("dt-pagination");
        if (!bar) {
            bar = document.createElement("div");
            bar.id = "dt-pagination";
            bar.className = "pagination-bar";
            document.body.appendChild(bar);
        }
        var html =
            '<span class="page-info">' + T("Ko'rsatilmoqda {0}–{1} / {2} ta", from, to, count) + "</span>";
        html += '<div class="page-btns">';
        html +=
            '<button class="btn btn-sm btn-secondary btn-nav btn-edge" title="' + T("Birinchi sahifa") + '" aria-label="' + T("Birinchi sahifa") + '" ' +
            (page === 1 ? "disabled" : "") +
            ' onclick="dtGo(\'' + name + "\', 1)\">" + ICON_FIRST + "</button>";
        html +=
            '<button class="btn btn-sm btn-secondary btn-nav" title="' + T("Oldingi sahifa") + '" ' +
            (page === 1 ? "disabled" : "") +
            ' onclick="dtGo(\'' + name + "\', " + (page - 1) + ')">' + ICON_PREV + T("Oldingi") + "</button>";
        pageWindow(page, totalPages).forEach(function (p) {
            html +=
                '<button class="btn btn-sm ' +
                (p === page ? "btn-primary" : "btn-secondary") +
                '" onclick="dtGo(\'' + name + "\', " + p + ')">' + p + "</button>";
        });
        html +=
            '<button class="btn btn-sm btn-secondary btn-nav" title="' + T("Keyingi sahifa") + '" ' +
            (page === totalPages ? "disabled" : "") +
            ' onclick="dtGo(\'' + name + "\', " + (page + 1) + ')">' + T("Keyingi") + ICON_NEXT + "</button>";
        html +=
            '<button class="btn btn-sm btn-secondary btn-nav btn-edge" title="' + T("Oxirgi sahifa") + ' (' + totalPages + ')" aria-label="' + T("Oxirgi sahifa") + '" ' +
            (page === totalPages ? "disabled" : "") +
            ' onclick="dtGo(\'' + name + "\', " + totalPages + ')">' + ICON_LAST + "</button>";
        html += "</div>";
        bar.innerHTML = html;
        document.body.classList.add("has-pag");
    }

    // =====================================================================
    // 1) SERVER REJIMI
    // =====================================================================
    function serverRender(s) {
        var pages = Math.max(1, Math.ceil(s.total / s.per));
        var from = s.total ? (s.page - 1) * s.per + 1 : 0;
        var to = Math.min(s.page * s.per, s.total);
        renderBar(s.name, s.page, pages, from, to, s.total);
    }

    // Joriy holatdan URL parametrlari (msg/kind kabi bir martalik parametrlarsiz)
    function serverParams(s) {
        var params = new URLSearchParams(window.location.search);
        ["msg", "kind", "page"].forEach(function (k) { params.delete(k); });
        Object.keys(s.inputs).forEach(function (idx) {
            var v = s.inputs[idx].value.trim();
            if (v) params.set("f" + idx, v);
            else params.delete("f" + idx);
        });
        // Umumiy qidiruv maydoni bo'lsa — q; bo'lmasa q faqat birinchi yuklanishda ishlatiladi
        if (s.search) {
            var q = s.search.value.trim();
            if (q) params.set("q", q); else params.delete("q");
        } else if (s.touched) {
            params.delete("q");
        }
        if (s.page > 1) params.set("page", s.page);
        return params;
    }

    // Excel kabi eksport havolalariga joriy filtrlarni qo'shish
    function syncExportLinks(params) {
        var p = new URLSearchParams(params);
        ["page", "per", "msg", "kind"].forEach(function (k) { p.delete(k); });
        var qs = p.toString();
        document.querySelectorAll("a[data-export]").forEach(function (a) {
            var base = a.getAttribute("href").split("?")[0];
            a.setAttribute("href", qs ? base + "?" + qs : base);
        });
    }

    function serverLoad(s) {
        var params = serverParams(s);
        var qs = params.toString();
        var url = window.location.pathname + (qs ? "?" + qs : "");
        var my = ++s.seq;
        s.table.classList.add("dt-loading");
        fetch(url, { headers: { "X-Requested-With": "fetch" }, credentials: "same-origin" })
            .then(function (r) {
                if (r.redirected && r.url.indexOf("/login") !== -1) { window.location.href = r.url; return null; }
                return r.text();
            })
            .then(function (html) {
                if (html === null || my !== s.seq) return;   // eskirgan javob
                var doc = new DOMParser().parseFromString(html, "text/html");
                var fresh = doc.getElementById("table-" + s.name);
                if (!fresh) { window.location.href = url; return; }
                s.tbody.innerHTML = fresh.querySelector("tbody").innerHTML;
                s.total = parseInt(fresh.dataset.total, 10) || 0;
                s.page = parseInt(fresh.dataset.page, 10) || 1;
                s.per = parseInt(fresh.dataset.per, 10) || s.per;
                history.replaceState(null, "", url);
                syncExportLinks(params);
                serverRender(s);
            })
            .catch(function () { window.location.href = url; })
            .then(function () { if (my === s.seq) s.table.classList.remove("dt-loading"); });
    }

    function initServerTable(name, table) {
        var s = {
            server: true,
            name: name,
            table: table,
            tbody: table.querySelector("tbody"),
            total: parseInt(table.dataset.total, 10) || 0,
            page: parseInt(table.dataset.page, 10) || 1,
            per: parseInt(table.dataset.per, 10) || 10,
            inputs: {},
            search: document.getElementById("search-" + name),
            seq: 0,
            timer: null,
            touched: false,
        };
        state[name] = s;
        var urlParams = new URLSearchParams(window.location.search);

        function onChange() {
            s.touched = true;
            clearTimeout(s.timer);
            s.timer = setTimeout(function () { s.page = 1; serverLoad(s); }, 300);
        }
        // Ustun filtrlari: indeks = ustun tartibi; qiymat URL'dan tiklanadi
        var colInputs = table.querySelectorAll("thead .col-filter");
        Array.prototype.forEach.call(colInputs, function (inp) {
            var th = inp.closest("th");
            var idx = th ? Array.prototype.indexOf.call(th.parentNode.children, th) : 0;
            s.inputs[idx] = inp;
            var v = urlParams.get("f" + idx);
            if (v) inp.value = v;
            inp.addEventListener("input", onChange);
        });
        if (s.search) s.search.addEventListener("input", onChange);
        syncExportLinks(urlParams);
        serverRender(s);
    }

    // =====================================================================
    // 2) ODDIY (BRAUZER) REJIMI — kichik jadvallar uchun
    // =====================================================================
    function render(s) {
        var allRows = s.allRows;
        var filtered = s.filtered;
        var pageSize = s.pageSize;
        var total = Math.max(1, Math.ceil(filtered.length / pageSize));
        if (s.page > total) s.page = total;
        if (s.page < 1) s.page = 1;
        var start = (s.page - 1) * pageSize;
        var end = start + pageSize;

        allRows.forEach(function (r) { r.style.display = "none"; });
        filtered.slice(start, end).forEach(function (r) { r.style.display = ""; });

        // "Hech narsa topilmadi" qatori (faqat qidiruv natijasi bo'sh bo'lsa)
        var emptyRow = s.tbody.querySelector("tr.dt-empty");
        if (filtered.length === 0 && allRows.length > 0) {
            if (!emptyRow) {
                emptyRow = document.createElement("tr");
                emptyRow.className = "dt-empty";
                var cols = s.table.querySelectorAll("thead th").length;
                emptyRow.innerHTML =
                    '<td colspan="' + cols + '" class="empty-text">' + T("Hech narsa topilmadi") + "</td>";
                s.tbody.appendChild(emptyRow);
            }
            emptyRow.style.display = "";
        } else if (emptyRow) {
            emptyRow.style.display = "none";
        }
        renderBar(s.name, s.page, total, filtered.length ? start + 1 : 0, Math.min(end, filtered.length), filtered.length);
    }

    function applyFilters(s) {
        var allRows = s.allRows;
        s.filtered = allRows.filter(function (r) {
            // Global qidiruv (barcha ustunlar bo'ylab)
            if (s.globalQ && r.textContent.toLowerCase().indexOf(s.globalQ) === -1) return false;
            // Har bir ustun uchun alohida filtr
            var cells = r.querySelectorAll("td");
            for (var col in s.colFilters) {
                var q = s.colFilters[col];
                if (!q) continue;
                var cell = cells[col];
                if (!cell || cell.textContent.toLowerCase().indexOf(q) === -1) return false;
            }
            return true;
        });
        render(s);
    }

    function initDataTable(name, pageSize) {
        pageSize = pageSize || 10;
        var table = document.getElementById("table-" + name);
        if (!table) return;
        if (table.dataset.server) { initServerTable(name, table); return; }

        var tbody = table.querySelector("tbody");
        var allRows = Array.prototype.filter.call(
            tbody.querySelectorAll("tr"),
            function (r) { return !r.querySelector("td.empty-text"); }
        );
        var s = {
            name: name,
            table: table,
            tbody: tbody,
            allRows: allRows,
            filtered: allRows.slice(),
            page: 1,
            pageSize: pageSize,
            globalQ: "",
            colFilters: {},
        };
        state[name] = s;

        var input = document.getElementById("search-" + name);
        if (input) {
            input.addEventListener("input", function () {
                s.globalQ = input.value.trim().toLowerCase();
                s.page = 1;
                applyFilters(s);
            });
        }

        // Har bir ustun nomi ostida alohida filtr (thead ichidagi .col-filter)
        var colInputs = table.querySelectorAll("thead .col-filter");
        Array.prototype.forEach.call(colInputs, function (inp) {
            var th = inp.closest("th");
            var colIdx = th ? Array.prototype.indexOf.call(th.parentNode.children, th) : 0;
            inp.addEventListener("input", function () {
                var q = inp.value.trim().toLowerCase();
                if (q) s.colFilters[colIdx] = q;
                else delete s.colFilters[colIdx];
                s.page = 1;
                applyFilters(s);
            });
        });

        applyFilters(s);
    }

    window.initDataTable = initDataTable;
    window.dtGo = function (name, page) {
        var s = state[name];
        if (!s) return;
        if (s.server) {
            var pages = Math.max(1, Math.ceil(s.total / s.per));
            s.page = Math.max(1, Math.min(pages, page));
            serverLoad(s);
            return;
        }
        var total = Math.max(1, Math.ceil(s.filtered.length / s.pageSize));
        s.page = Math.max(1, Math.min(total, page));
        render(s);
    };
})();
