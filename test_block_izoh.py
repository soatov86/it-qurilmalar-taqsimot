"""Foydalanuvchini bloklash / faollashtirish va xodimlar izohi testlari.

Ishlab turgan serverga so'rov yuboradi (BASE) va o'zi yaratgan yozuvlarni oxirida o'chiradi.
Diqqat: haqiqiy bazada emas, nusxa yoki bo'sh bazada ishga tushiring.
"""
import io
import os
import sqlite3

import testdb
import sys
import time
from urllib.parse import unquote

import requests

import csrf_helper  # noqa: F401 — POST so'rovlarga CSRF tokeni (brauzerdagi kabi)
from openpyxl import Workbook, load_workbook

BASE = "http://127.0.0.1:8000"
DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "it_hisobot.db")
results = []


def check(name, ok, detail=""):
    results.append(ok)
    print(("PASS" if ok else "FAIL"), "-", name, detail)


def loc(r):
    return unquote(r.headers.get("Location", ""))


def one(sql, *args):
    con = testdb.connect()
    try:
        return con.execute(sql, args).fetchone()
    finally:
        con.close()


run = int(time.time() * 1000)
LOGIN = f"blk{run % 100000000}"
PASS = "blk12345"

admin = requests.Session()
r = admin.post(BASE + "/login", data={"login": "admin", "password": "admin"}, allow_redirects=False)
check("Admin login", r.status_code == 302)
admin_id = one("SELECT id FROM users WHERE login='admin'")[0]

# ===================== 1. Foydalanuvchini bloklash =====================
r = admin.post(BASE + "/admin/users/create", data={"login": LOGIN, "password": PASS, "full_name": "Blok Test"}, allow_redirects=False)
uid = one("SELECT id FROM users WHERE login=?", LOGIN)[0]
check("1a. Test foydalanuvchi yaratildi", bool(uid))

u = requests.Session()
r = u.post(BASE + "/login", data={"login": LOGIN, "password": PASS}, allow_redirects=False)
check("1b. Faol foydalanuvchi kira oladi", r.status_code == 302 and "/login" not in loc(r), loc(r))
r = u.get(BASE + "/dashboard", allow_redirects=False)
check("1c. Sessiya ishlayapti (huquqsiz sahifa -> 403, login'ga emas)", r.status_code == 403, str(r.status_code))

r = admin.post(BASE + f"/admin/users/{uid}/toggle_active", allow_redirects=False)
check("1d. Admin bloklaydi", "bloklandi" in loc(r) and "kind=error" not in loc(r), loc(r))
check("1e. Bazada is_active = 0", one("SELECT is_active FROM users WHERE id=?", uid)[0] in (0, False))
r = u.get(BASE + "/dashboard", allow_redirects=False)
check("1f. Ochiq sessiya darhol to'xtadi (-> /login)", r.status_code == 302 and loc(r).split("?")[0].endswith("/login"), f"{r.status_code} {loc(r)}")
r = requests.post(BASE + "/login", data={"login": LOGIN, "password": PASS}, allow_redirects=False)
check("1g. Bloklangan foydalanuvchi kira olmaydi (403 + xabar)", r.status_code == 403 and "o&#39;chirilgan" in r.text, str(r.status_code))
r = requests.post(BASE + "/login", data={"login": LOGIN, "password": "notogri"}, allow_redirects=False)
check("1h. Noto'g'ri parolda 'bloklangan' deb oshkor qilinmaydi (401)", r.status_code == 401, str(r.status_code))

r = admin.post(BASE + f"/admin/users/{admin_id}/toggle_active", allow_redirects=False)
check("1i. Admin o'zini bloklay olmaydi", "kind=error" in loc(r) and "bloklay olmaysiz" in loc(r), loc(r))
check("1j. Admin faolligicha qoldi", one("SELECT is_active FROM users WHERE id=?", admin_id)[0] not in (0, False))

r = admin.get(BASE + "/admin")
check("1k. Admin panelda 'Bloklangan' holati va faollashtirish tugmasi",
      "Bloklangan" in r.text and f'data-id="{uid}" data-login="{LOGIN}" data-active="0"' in r.text)
r = admin.get(BASE + "/admin/users/excel")
ws = load_workbook(io.BytesIO(r.content)).active
hdr = [c.value for c in ws[1]]
row = next((ws[i] for i in range(2, ws.max_row + 1) if ws.cell(i, 1).value == LOGIN), None)
check("1l. Eksportda 'Holat' ustuni", "Holat" in hdr and row is not None and row[hdr.index("Holat")].value == "Bloklangan", str(hdr))

r = admin.post(BASE + f"/admin/users/{uid}/toggle_active", allow_redirects=False)
check("1m. Admin qayta faollashtiradi", "faollashtirildi" in loc(r), loc(r))
r = requests.post(BASE + "/login", data={"login": LOGIN, "password": PASS}, allow_redirects=False)
check("1n. Faollashtirilgach yana kira oladi", r.status_code == 302 and "/login" not in loc(r), loc(r))

# ===================== 2. Xodimlar izohi =====================
con = testdb.connect()
taken = {row[0] for row in con.execute("SELECT tabel_raqami FROM xodimlar")}
con.close()
n = run % 9000 + 1000
while str(n) in taken:
    n = n + 1 if n < 9999 else 1000
TABEL = str(n)
IZOH = f"Izoh test {run}"

r = admin.post(BASE + "/xodimlar/create", data={"tabel_raqami": TABEL, "ism_familiyasi": "Izoh Test",
                                                "bo_lim_kodi": "IZ", "bo_lim_nomi": "Izoh bo'limi", "izoh": IZOH},
               allow_redirects=False)
xid, izoh_db = one("SELECT id, izoh FROM xodimlar WHERE tabel_raqami=?", TABEL)
check("2a. Xodim izoh bilan yaratildi", izoh_db == IZOH, str(izoh_db))
r = admin.get(BASE + "/xodimlar", params={"f5": IZOH})
check("2b. Jadvalda Izoh ustuni va izoh bo'yicha filtr (f5)", ">Izoh</span>" in r.text and IZOH in r.text
      and 'data-total="1"' in r.text, "")
r = admin.post(BASE + f"/xodimlar/{xid}/update", data={"tabel_raqami": TABEL, "ism_familiyasi": "Izoh Test",
                                                        "bo_lim_kodi": "IZ", "bo_lim_nomi": "Izoh bo'limi",
                                                        "izoh": IZOH + " (yangi)"}, allow_redirects=False)
check("2c. Izoh tahrirlandi", one("SELECT izoh FROM xodimlar WHERE id=?", xid)[0] == IZOH + " (yangi)")
r = admin.get(BASE + "/xodimlar/excel", params={"f0": TABEL})
ws = load_workbook(io.BytesIO(r.content)).active
hdr = [c.value for c in ws[1]]
check("2d. Eksportda izoh", "Izoh" in hdr and ws.cell(2, hdr.index("Izoh") + 1).value == IZOH + " (yangi)", str(hdr))


def xlsx(header, rows):
    wb = Workbook()
    ws = wb.active
    ws.append(header)
    for row in rows:
        ws.append(row)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


# Importda "Izoh" ustuni bo'lmasa — izoh saqlanadi; bo'lsa — yangilanadi
data = xlsx(["Tabel raqami", "Ism familiyasi", "Bo'lim kodi", "Bo'lim nomi"], [[TABEL, "Izoh Test", "IZ", "Izoh bo'limi"]])
admin.post(BASE + "/xodimlar/import", files={"file": ("a.xlsx", data)}, allow_redirects=False)
check("2e. Importda Izoh ustuni yo'q -> izoh saqlandi", one("SELECT izoh FROM xodimlar WHERE id=?", xid)[0] == IZOH + " (yangi)")
data = xlsx(["Tabel raqami", "Ism familiyasi", "Bo'lim kodi", "Bo'lim nomi", "Комментарий"], [[TABEL, "Izoh Test", "IZ", "Izoh bo'limi", "Importdan izoh"]])
admin.post(BASE + "/xodimlar/import", files={"file": ("a.xlsx", data)}, allow_redirects=False)
check("2f. Importda (RU sarlavha) izoh yangilandi", one("SELECT izoh FROM xodimlar WHERE id=?", xid)[0] == "Importdan izoh")

# ---------- Tozalash ----------
admin.post(BASE + f"/xodimlar/{xid}/delete", allow_redirects=False)
admin.post(BASE + f"/admin/users/{uid}/delete", allow_redirects=False)
left = one("SELECT (SELECT COUNT(*) FROM xodimlar WHERE id=?) + (SELECT COUNT(*) FROM users WHERE id=?)", xid, uid)[0]
check("Tozalash: test yozuvlari o'chirildi", left == 0, f"qolgan={left}")

print()
print("NATIJALAR:", "BARCHA O'TDI" if all(results) else f"{results.count(False)} ta MAG'LUB")
sys.exit(0 if all(results) else 1)
