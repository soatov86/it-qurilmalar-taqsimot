"""Bazaga bog'liq joylar testi (SQLite / PostgreSQL / MySQL bir xil ishlashi kerak).

Sana-vaqt filtrlari, qo'shimcha sana maydoni filtri, statusda taqsimotsiz qurilmalar oxirida,
admin "Ma'lumotlar bazasi" oynasi. Ishlab turgan serverga so'rov yuboradi (BASE),
o'zi yaratgan yozuvlarni oxirida o'chiradi.
"""
import re
import sys
import time
from urllib.parse import unquote

import requests

import csrf_helper  # noqa: F401 — POST so'rovlarga CSRF tokeni (brauzerdagi kabi)

import testdb

BASE = "http://127.0.0.1:8000"
results = []


def check(name, ok, detail=""):
    results.append(ok)
    print(("PASS" if ok else "FAIL"), "-", name, detail)


def one(sql, *args):
    con = testdb.connect()
    try:
        return con.execute(sql, args).fetchone()
    finally:
        con.close()


run = int(time.time()) % 10**7
INV_A, INV_B = f"DBC{run}a", f"DBC{run}b"
TABEL = f"{run % 10000:04d}"
s = requests.Session()
r = s.post(BASE + "/login", data={"login": "admin", "password": "admin"}, allow_redirects=False)
check("Admin login", r.status_code == 302)

# --- tayyorlash: xodim, 2 qurilma (biri berilgan), sana maydoni
while one("SELECT 1 FROM xodimlar WHERE tabel_raqami=?", TABEL):
    TABEL = f"{(int(TABEL) + 1) % 10000:04d}"
s.post(BASE + "/xodimlar/create", data={"tabel_raqami": TABEL, "ism_familiyasi": "DB Compat",
       "bo_lim_kodi": "D1", "bo_lim_nomi": "DB"}, allow_redirects=False)
xid = one("SELECT id FROM xodimlar WHERE tabel_raqami=?", TABEL)[0]
F_SANA = f"Kafolat{run}"
s.post(BASE + "/admin/maydonlar/create", data={"nomi": F_SANA, "turi": "sana"}, allow_redirects=False)
mid = one("SELECT id FROM qurilma_maydonlari WHERE nomi=?", F_SANA)[0]
for inv in (INV_A, INV_B):
    s.post(BASE + "/qurilmalar/create", data={"turi": "PC", "modeli": "DBC", "seria_raqami": "SN" + inv,
           "inventar_raqami": inv, "berilgan_sana": "2026-03-07", f"m_{mid}": "2029-12-31"}, allow_redirects=False)
qa = one("SELECT id FROM qurilmalar WHERE inventar_raqami=?", INV_A)[0]
qb = one("SELECT id FROM qurilmalar WHERE inventar_raqami=?", INV_B)[0]
s.post(BASE + "/taqsimot/berish", data={"xodim_id": xid, "qurilma_id": qa, "vaqt": "2026-04-05T13:45:10"},
       allow_redirects=False)
check("Tayyorlash", bool(xid and qa and qb))

# --- sana-vaqt filtrlari (jadvalda ko'rinadigan dd.mm.yyyy HH:MM:SS bo'yicha)
r = s.get(BASE + "/taqsimot/tarix?f0=" + INV_A + "&f6=05.04.2026 13:45")
check("Tarix: vaqt filtri (dd.mm.yyyy HH:MM)", r.status_code == 200 and f"<td>{INV_A}</td>" in r.text, str(r.status_code))
r = s.get(BASE + "/taqsimot/tarix?f0=" + INV_A + "&f6=06.04.2026")
check("Tarix: mos kelmaydigan sana", r.status_code == 200 and f"<td>{INV_A}</td>" not in r.text)
r = s.get(BASE + "/qurilmalar?f0=DBC" + str(run) + "&f4=07.03.2026")
check("Qurilmalar: berilgan sana filtri (dd.mm.yyyy)", f"<td>{INV_A}</td>" in r.text and f"<td>{INV_B}</td>" in r.text)
r = s.get(BASE + "/qurilmalar?f0=DBC" + str(run) + "&f4=08.03.2026")
check("Qurilmalar: boshqa sana — topilmaydi", f"<td>{INV_A}</td>" not in r.text)
r = s.get(BASE + "/taqsimot?f0=" + INV_A + "&f6=13:45:10")
check("Status: vaqt filtri (soat)", r.status_code == 200 and f"<td>{INV_A}</td>" in r.text)
names = [n for n, in testdb.connect().execute("SELECT nomi FROM qurilma_maydonlari ORDER BY tartib, id").fetchall()]
r = s.get(BASE + f"/qurilmalar?f0=DBC{run}&f{8 + names.index(F_SANA)}=12.2029")
check("Qo'shimcha sana maydoni filtri", f"<td>{INV_A}</td>" in r.text and f"<td>{INV_B}</td>" in r.text)
r = s.get(BASE + "/taqsimot/excel?f6=05.04.2026")
check("Excel eksport sana filtri bilan", r.status_code == 200 and r.content[:2] == b"PK")

# --- status: taqsimoti yo'q qurilma ro'yxat oxirida (NULL'lar oxirida)
r = s.get(BASE + f"/taqsimot?f0=DBC{run}&per=100")
pos_a, pos_b = r.text.find(f"<td>{INV_A}</td>"), r.text.find(f"<td>{INV_B}</td>")
check("Status: taqsimotsiz qurilma oxirida", 0 < pos_a < pos_b, f"{pos_a} {pos_b}")
total = int(re.search(r'data-total="(\d+)"', s.get(BASE + "/taqsimot?per=1").text).group(1))
last_page = s.get(BASE + f"/taqsimot?per=1&page={total}").text
check("Status: oxirgi sahifada taqsimoti yo'q qurilma", "—" in last_page)

# --- admin "Ma'lumotlar bazasi"
r = s.get(BASE + "/admin/database")
check("DB konsol: jadvallar ro'yxati", r.status_code == 200 and "qurilmalar" in r.text and "sozlamalar" in r.text)
r = s.get(BASE + "/admin/database/table/qurilmalar?f0=" + INV_A)
check("DB konsol: qatorlar", r.status_code == 200)
r = s.get(BASE + "/admin/database/table/users/structure")
check("DB konsol: struktura", r.status_code == 200 and "auth_source" in r.text)
r = s.post(BASE + "/admin/database/sql", data={"query": f"SELECT inventar_raqami, LOWER(inventar_raqami) AS kichik FROM qurilmalar WHERE inventar_raqami = '{INV_A}'"})
check("DB konsol: SQL SELECT", r.status_code == 200 and INV_A.lower() in r.text)
r = s.get(BASE + f"/admin/database/table/qurilmalar/row/{qb}/edit")
check("DB konsol: qator tahrirlash sahifasi", r.status_code == 200 and INV_B in r.text)

# --- tozalash
for (tid,) in testdb.connect().execute("SELECT id FROM taqsimotlar WHERE qurilma_id=?", (qa,)).fetchall():
    s.post(BASE + f"/taqsimot/{tid}/delete", allow_redirects=False)
for q in (qa, qb):
    s.post(BASE + f"/qurilmalar/{q}/delete", allow_redirects=False)
s.post(BASE + f"/xodimlar/{xid}/delete", allow_redirects=False)
s.post(BASE + f"/admin/maydonlar/{mid}/delete", allow_redirects=False)
check("Tozalash", one("SELECT 1 FROM qurilmalar WHERE id IN (?, ?)", qa, qb) is None
      and one("SELECT 1 FROM xodimlar WHERE id=?", xid) is None)

passed = sum(results)
print(f"\n{passed}/{len(results)} passed")
sys.exit(0 if passed == len(results) else 1)
