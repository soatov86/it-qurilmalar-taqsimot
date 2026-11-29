"""To'liq funksional test: login, xodim, qurilma, taqsimot, Excel.
Idempotent: har ishga tushirishda unikal qiymatlar ishlatiladi va
yaratilgan test yozuvlari oxirida tozalanadi."""
import re
import sqlite3

import testdb
import time

import requests

import csrf_helper  # noqa: F401 — POST so'rovlarga CSRF tokeni (brauzerdagi kabi)
import sys

BASE = "http://127.0.0.1:8000"
results = []

# Har bir ishga tushirishda unikal qiymatlar (dublikat chiqmasligi uchun)
RUN_MS = int(time.time() * 1000)
TABEL = f"{RUN_MS % 10000:04d}"   # 4 belgi
SERIA = f"SN{RUN_MS}"             # unikal
INVENTAR = f"INV{RUN_MS}"         # unikal


def check(name, cond, extra=""):
    status = "PASS" if cond else "FAIL"
    results.append(f"[{status}] {name} {extra}")
    print(f"[{status}] {name} {extra}", flush=True)


s = requests.Session()

# 1. GET /login
r = s.get(BASE + "/login", timeout=10)
check("GET /login", r.status_code == 200, f"-> {r.status_code}")

# 2. POST /login (admin/admin)
r = s.post(BASE + "/login", data={"login": "admin", "password": "admin"}, timeout=10, allow_redirects=False)
check("POST /login (admin/admin)", r.status_code in (302, 200), f"-> {r.status_code}, loc={r.headers.get('Location')}")

# 3. GET /dashboard
r = s.get(BASE + "/dashboard", timeout=10)
check("GET /dashboard", r.status_code == 200, f"-> {r.status_code}")

# 4. Xodim qo'shish (unikal tabel)
r = s.post(
    BASE + "/xodimlar/create",
    data={"tabel_raqami": TABEL, "ism_familiyasi": "Test Xodim", "bo_lim_kodi": "IT-01", "bo_lim_nomi": "IT Bo'limi"},
    timeout=10,
    allow_redirects=False,
)
check("POST /xodimlar/create", r.status_code == 302 and "kind=error" not in r.headers.get("Location", ""), f"-> {r.headers.get('Location')}")

# Yangi xodim ID sini topamiz
# Jadval endi server tomonda sahifalanadi — yangi xodimni tabel raqami filtri (f0) bilan topamiz
r = s.get(BASE + "/xodimlar", params={"f0": TABEL}, timeout=10)
m = re.search(r'data-id="(\d+)"\s*data-tabel="' + TABEL + '"', r.text)
xodim_id = m.group(1) if m else None
check("Yangi xodim ID topildi", bool(xodim_id), f"-> id={xodim_id}")

# 5. Qurilma qo'shish (unikal seria + inventar)
r = s.post(
    BASE + "/qurilmalar/create",
    data={"turi": "Noutbuk", "modeli": "Dell Latitude 5420", "seria_raqami": SERIA, "inventar_raqami": INVENTAR},
    timeout=10,
    allow_redirects=False,
)
check("POST /qurilmalar/create", r.status_code == 302 and "kind=error" not in r.headers.get("Location", ""), f"-> {r.headers.get('Location')}")

# Yangi qurilma ID sini topamiz
# Seria raqami filtri (f3) bilan — yangi qurilma birinchi sahifada bo'lishi kafolatlanadi
r = s.get(BASE + "/qurilmalar", params={"f3": SERIA}, timeout=10)
m = re.search(r'data-id="(\d+)"[^>]*data-seria="' + re.escape(SERIA) + '"', r.text)
qurilma_id = m.group(1) if m else None
check("Yangi qurilma ID topildi", bool(qurilma_id), f"-> id={qurilma_id}")

# 6. Taqsimot sahifasi
r = s.get(BASE + "/taqsimot", timeout=10)
check("GET /taqsimot", r.status_code == 200, f"-> {r.status_code}")

# 7. Qurilma berish (yangi xodim + yangi qurilma)
r = s.post(
    BASE + "/taqsimot/berish",
    data={"xodim_id": xodim_id, "qurilma_id": qurilma_id, "vaqt": "2026-01-15", "izoh": "Test taqsimot"},
    timeout=10,
    allow_redirects=False,
)
check("POST /taqsimot/berish", r.status_code == 302 and "kind=error" not in r.headers.get("Location", ""), f"-> {r.headers.get('Location')}")

# Biz yaratgan taqsimot ID sini DB dan olamiz (yangi qurilmaning eng so'nggi yozuvi)
con = testdb.connect()
cur = con.cursor()
cur.execute("SELECT MAX(id) FROM taqsimotlar WHERE qurilma_id = ?", (qurilma_id,))
taqsimot_id = cur.fetchone()[0]
con.close()
check("Yangi taqsimot ID topildi", taqsimot_id is not None, f"-> id={taqsimot_id}")

# 8. Excel export (Qurilmalar statusi)
r = s.get(BASE + "/taqsimot/excel", timeout=15)
is_xlsx = r.status_code == 200 and r.content[:4] == b"PK\x03\x04"
check("GET /taqsimot/excel", is_xlsx, f"-> {r.status_code}, bytes={len(r.content)}")

# 9. Excel export (Qurilmalar tarixi)
r = s.get(BASE + "/taqsimot/tarix/excel", timeout=15)
is_xlsx = r.status_code == 200 and r.content[:4] == b"PK\x03\x04"
check("GET /taqsimot/tarix/excel", is_xlsx, f"-> {r.status_code}, bytes={len(r.content)}")

# 10. Qurilma qaytarish (biz yaratgan taqsimot)
r = s.post(
    BASE + f"/taqsimot/{taqsimot_id}/qaytarish",
    data={"vaqt": "2026-02-01", "izoh": "Qaytarildi"},
    timeout=10,
    allow_redirects=False,
)
check("POST /taqsimot/{id}/qaytarish", r.status_code == 302 and "kind=error" not in r.headers.get("Location", ""), f"-> {r.headers.get('Location')}")

# 11. Logout
r = s.post(BASE + "/logout", timeout=10, allow_redirects=False)
check("POST /logout", r.status_code == 302, f"-> {r.status_code}")

# 12. Logout'dan keyin dashboard'ga kirish (redirect bo'lishi kerak)
r = s.get(BASE + "/dashboard", timeout=10, allow_redirects=False)
check("GET /dashboard (logout'dan keyin)", r.status_code == 302, f"-> {r.status_code}")

# ---------- Tozalish: yaratilgan test qurilma va xodimni o'chirish ----------
s2 = requests.Session()
s2.post(BASE + "/login", data={"login": "admin", "password": "admin"}, timeout=10, allow_redirects=False)
# Avval taqsimot tarixini o'chiramiz (qurilma/xodim faqat tarixsiz o'chiriladi)
r = s2.post(BASE + f"/taqsimot/{taqsimot_id}/delete", data={"next": "/taqsimot"}, timeout=10, allow_redirects=False)
check("Tozalish: taqsimot o'chirildi", r.status_code == 302 and "kind=error" not in r.headers.get("Location", ""), f"-> {r.headers.get('Location')}")
# Qurilma (endi qaytarilgan, tarixsiz) o'chirish
r = s2.post(BASE + f"/qurilmalar/{qurilma_id}/delete", timeout=10, allow_redirects=False)
check("Tozalish: qurilma o'chirildi", r.status_code == 302 and "kind=error" not in r.headers.get("Location", ""), f"-> {r.headers.get('Location')}")
# Xodim o'chirish (tarixi yo'q)
r = s2.post(BASE + f"/xodimlar/{xodim_id}/delete", timeout=10, allow_redirects=False)
check("Tozalish: xodim o'chirildi", r.status_code == 302 and "kind=error" not in r.headers.get("Location", ""), f"-> {r.headers.get('Location')}")

print("\n=== NATIJALAR ===")
passed = sum(1 for x in results if "[PASS]" in x)
print(f"{passed}/{len(results)} test o'tdi")
sys.exit(0 if passed == len(results) else 1)
