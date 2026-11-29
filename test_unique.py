"""Seriya raqami unikal testi + regressiya (inventar, tabel)."""
import re
import sqlite3
from urllib.parse import unquote

import requests

BASE = "http://127.0.0.1:8000"
results = []


def check(name, ok, detail=""):
    results.append(ok)
    print(("PASS" if ok else "FAIL"), "-", name, detail)


s = requests.Session()
r = s.post(BASE + "/login", data={"login": "admin", "password": "admin"}, allow_redirects=False)
check("Admin login", r.status_code == 302, f"-> {r.headers.get('Location')}")

# ---------- DB holati ----------
con = sqlite3.connect("it_hisobot.db")
cur = con.cursor()
cur.execute("SELECT name FROM sqlite_master WHERE type='index' AND tbl_name='qurilmalar'")
indexes = [row[0] for row in cur.fetchall()]
check("DB: ix_qurilmalar_seria_raqami indeksi mavjud", "ix_qurilmalar_seria_raqami" in indexes, str(indexes))
cur.execute("SELECT inventar_raqami, seria_raqami FROM qurilmalar LIMIT 1")
row_q = cur.fetchone()
cur.execute("SELECT tabel_raqami FROM xodimlar LIMIT 1")
row_x = cur.fetchone()
con.close()

# Bo'sh bazada (yangi o'rnatish / CI) — dublikat tekshiruvi uchun bazaviy yozuvlar yaratamiz
created_fixtures = []  # (jadval, unikal qiymat) — oxirida o'chiriladi
if row_q is None:
    s.post(BASE + "/qurilmalar/create",
           data={"turi": "Notebook", "modeli": "Unique Base", "seria_raqami": "UNQ-BASE-SN",
                 "inventar_raqami": "UNQ-BASE-INV"},
           timeout=10, allow_redirects=False)
    row_q = ("UNQ-BASE-INV", "UNQ-BASE-SN")
    created_fixtures.append(("qurilmalar", "UNQ-BASE-INV"))
if row_x is None:
    s.post(BASE + "/xodimlar/create",
           data={"tabel_raqami": "U901", "ism_familiyasi": "Unique Base",
                 "bo_lim_kodi": "T", "bo_lim_nomi": "Test"},
           timeout=10, allow_redirects=False)
    row_x = ("U901",)
    created_fixtures.append(("xodimlar", "U901"))
existing_inv, existing_sn = row_q
existing_tabel = row_x[0]
print(f"  (mavjud: inventar={existing_inv}, seria={existing_sn}, tabel={existing_tabel})")

# ---------- 1. Seria dublikat -> create ----------
r = s.post(BASE + "/qurilmalar/create",
           data={"turi": "Notebook", "modeli": "Test Model", "seria_raqami": existing_sn,
                 "inventar_raqami": "INV-SN-DUP-1"},
           timeout=10, allow_redirects=False)
loc = r.headers.get("Location", "")
check("1. Seria dublikat (create) -> bloklandi",
      r.status_code == 302 and "kind=error" in loc, loc)
check("1. Xato xabari to'g'ri", "Seriya raqami" in unquote(loc), "")

# ---------- 2. Inventar dublikat -> create (regressiya) ----------
r = s.post(BASE + "/qurilmalar/create",
           data={"turi": "Notebook", "modeli": "Test Model", "seria_raqami": "SN-INV-DUP-1",
                 "inventar_raqami": existing_inv},
           timeout=10, allow_redirects=False)
loc = r.headers.get("Location", "")
check("2. Inventar dublikat (create) -> bloklandi",
      r.status_code == 302 and "kind=error" in loc, loc)

# ---------- 3. Tabel dublikat -> create (regressiya) ----------
r = s.post(BASE + "/xodimlar/create",
           data={"tabel_raqami": existing_tabel, "ism_familiyasi": "Dublikat Test",
                 "telefon": "111", "bo_lim_kodi": "TEST", "bo_lim_nomi": "Test"},
           timeout=10, allow_redirects=False)
loc = r.headers.get("Location", "")
check("3. Tabel dublikat (create) -> bloklandi",
      r.status_code == 302 and "kind=error" in loc, loc)

# ---------- 4. Seria dublikat -> update ----------
# Avval test qurilmasi yaratamiz (unikal seria + inventar bilan)
r = s.post(BASE + "/qurilmalar/create",
           data={"turi": "Notebook", "modeli": "Update Test NB", "seria_raqami": "SN-UPD-TEST",
                 "inventar_raqami": "INV-UPD-TEST"},
           timeout=10, allow_redirects=False)
check("4a. Test qurilma yaratildi", r.status_code == 302 and "kind=error" not in r.headers.get("Location", ""),
      r.headers.get("Location", ""))

# Qurilma ID sini topish
r = s.get(BASE + "/qurilmalar", params={"f3": "SN-UPD-TEST"}, timeout=10)
m = re.search(r'data-id="(\d+)"[^>]*data-seria="SN-UPD-TEST"', r.text)
qid = m.group(1) if m else None
check("4b. Test qurilma ID topildi", bool(qid), f"-> id={qid}")

# Seriani boshqa qurilmaning seriasiga o'zgartirish urinishi
r = s.post(BASE + f"/qurilmalar/{qid}/update",
           data={"turi": "Notebook", "modeli": "Update Test NB", "seria_raqami": existing_sn,
                 "inventar_raqami": "INV-UPD-TEST"},
           timeout=10, allow_redirects=False)
loc = r.headers.get("Location", "")
check("4c. Seria dublikat (update) -> bloklandi",
      r.status_code == 302 and "kind=error" in loc, loc)
check("4c. Xato xabari to'g'ri", "Seriya raqami" in unquote(loc), "")

# O'z seriasini o'zgartirish (o'zgartirishsiz) -> o'tishi kerak
r = s.post(BASE + f"/qurilmalar/{qid}/update",
           data={"turi": "Notebook", "modeli": "Update Test NB", "seria_raqami": "SN-UPD-TEST",
                 "inventar_raqami": "INV-UPD-TEST"},
           timeout=10, allow_redirects=False)
loc = r.headers.get("Location", "")
check("4d. O'z seriyasini saqlash -> o'tdi",
      r.status_code == 302 and "kind=error" not in loc, loc)

# ---------- Tozalash: test qurilmani o'chirish ----------
r = s.post(BASE + f"/qurilmalar/{qid}/delete", timeout=10, allow_redirects=False)
loc = r.headers.get("Location", "")
check("Tozalish: test qurilma o'chirildi", r.status_code == 302 and "kind=error" not in loc, loc)

# Yakuniy DB holati
con = sqlite3.connect("it_hisobot.db")
cur = con.cursor()
# Bo'sh bazada yaratilgan bazaviy yozuvlarni o'chirish (ilova API orqali)
for table, value in created_fixtures:
    if table == "qurilmalar":
        fid = cur.execute("SELECT id FROM qurilmalar WHERE inventar_raqami=?", (value,)).fetchone()
        if fid:
            s.post(BASE + f"/qurilmalar/{fid[0]}/delete", timeout=10, allow_redirects=False)
    else:
        fid = cur.execute("SELECT id FROM xodimlar WHERE tabel_raqami=?", (value,)).fetchone()
        if fid:
            s.post(BASE + f"/xodimlar/{fid[0]}/delete", timeout=10, allow_redirects=False)
cur.execute("SELECT COUNT(*) FROM qurilmalar WHERE inventar_raqami = 'INV-UPD-TEST'")
left = cur.fetchone()[0]
con.close()
check("Tozalish: DB da iz qolmadi", left == 0, f"qolgan={left}")

print()
print("NATIJALAR:", "BARCHA O'TDI" if all(results) else f"{results.count(False)} ta MAG'LUB")

import sys  # noqa: E402 — CI uchun: xato bo'lsa nol bo'lmagan chiqish kodi
sys.exit(0 if all(results) else 1)
