"""Exceldan import / Excelga eksport testlari (xodimlar, qurilmalar, tarix, foydalanuvchilar).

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


def xlsx(header, rows):
    wb = Workbook()
    ws = wb.active
    ws.append(header)
    for r in rows:
        ws.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def upload(s, url, data, name="test.xlsx"):
    r = s.post(BASE + url, files={"file": (name, data)}, allow_redirects=False, timeout=30)
    loc = unquote(r.headers.get("Location", ""))
    return r.status_code, loc


def db():
    return testdb.connect()


s = requests.Session()
r = s.post(BASE + "/login", data={"login": "admin", "password": "admin"}, allow_redirects=False)
check("Admin login", r.status_code == 302)

# Unikal qiymatlar (tabel — 4 belgi)
run = int(time.time() * 1000)
con = db()
taken = {row[0] for row in con.execute("SELECT tabel_raqami FROM xodimlar")}
con.close()
tabels = []
n = run % 9000 + 1000
while len(tabels) < 2:
    if str(n) not in taken:
        tabels.append(str(n))
    n = n + 1 if n < 9999 else 1000
T1, T2 = tabels
INV1, INV2 = f"IMPX-{run}-1", f"IMPX-{run}-2"
SN1, SN2 = f"IMPSN-{run}-1", f"IMPSN-{run}-2"
LOGIN = f"imp{run % 100000000}"

# ---------- 1. Xodimlar: import (ruscha sarlavhalar) ----------
data = xlsx(["Табельный номер", "Ф.И.О.", "Номер телефона", "Код отдела", "Название отдела"],
            [[T1, "Import Test Bir", "+998 90 111 11 11", "IMP", "Import bo'limi"],
             [int(T2), "Import Test Ikki", None, "IMP", "Import bo'limi"]])
code, loc = upload(s, "/xodimlar/import", data)
check("1a. Xodimlar import (RU sarlavha) -> muvaffaqiyatli", code == 302 and "kind=error" not in loc and "2 ta qo'shildi" in loc, loc)
con = db()
x1 = con.execute("SELECT id, ism_familiyasi, telefon FROM xodimlar WHERE tabel_raqami=?", (T1,)).fetchone()
x2 = con.execute("SELECT id FROM xodimlar WHERE tabel_raqami=?", (T2,)).fetchone()
con.close()
check("1b. Ikkala xodim bazada (son ko'rinishidagi tabel ham matn bo'ldi)", bool(x1 and x2), f"{x1} {x2}")

# Yangilash + xatoli qator -> hech narsa o'zgarmasligi kerak
data = xlsx(["Tabel raqami", "Ism familiyasi", "Bo'lim kodi", "Bo'lim nomi"],
            [[T1, "Import Test YANGILANGAN", "IMP", "Import bo'limi"],
             [T2, "", "IMP", "Import bo'limi"]])
code, loc = upload(s, "/xodimlar/import", data)
con = db()
ism = con.execute("SELECT ism_familiyasi FROM xodimlar WHERE tabel_raqami=?", (T1,)).fetchone()[0]
con.close()
check("1c. Xatoli fayl -> import bekor qilindi", "kind=error" in loc and "3-qator" in loc, loc[:120])
check("1d. Xatoli importda 1-qator ham o'zgarmadi (hammasi yoki hech narsa)", ism == "Import Test Bir", ism)

data = xlsx(["Tabel raqami", "Ism familiyasi", "Bo'lim kodi", "Bo'lim nomi"],
            [[T1, "Import Test YANGILANGAN", "IMP", "Import bo'limi"]])
code, loc = upload(s, "/xodimlar/import", data)
con = db()
ism = con.execute("SELECT ism_familiyasi FROM xodimlar WHERE tabel_raqami=?", (T1,)).fetchone()[0]
con.close()
check("1e. Mavjud xodim yangilandi", "1 ta yangilandi" in loc and ism == "Import Test YANGILANGAN", loc)

r = s.get(BASE + "/xodimlar/excel", params={"f4": "Import bo'limi"})
ws = load_workbook(io.BytesIO(r.content)).active
vals = [c.value for c in ws[2]] if ws.max_row > 1 else []
check("1f. Xodimlar eksporti (filtr bilan)", r.status_code == 200 and ws.max_row == 3 and T1 in [ws.cell(i, 1).value for i in (2, 3)], f"qatorlar={ws.max_row - 1}")
r = s.get(BASE + "/xodimlar/shablon")
hdr = [c.value for c in load_workbook(io.BytesIO(r.content)).active[1]]
check("1g. Xodimlar shabloni (majburiylar *)", r.status_code == 200 and "Tabel raqami *" in hdr, str(hdr))

# Noto'g'ri fayl / majburiy ustun yo'q
code, loc = upload(s, "/xodimlar/import", b"bu excel emas", "x.txt")
check("1h. Excel bo'lmagan fayl -> tushunarli xato", "kind=error" in loc and ".xlsx" in loc, loc[:100])
code, loc = upload(s, "/xodimlar/import", xlsx(["Tabel raqami", "Ism familiyasi"], [["9", "A"]]))
check("1i. Majburiy ustun yo'q -> xato", "kind=error" in loc and "topilmadi" in loc, loc[:120])

# ---------- 2. Qurilmalar: import (inglizcha sarlavhalar) ----------
data = xlsx(["Inventory number", "Type", "Model", "Serial number", "Issue date"],
            [[INV1, "Notebook", "Import Model A", SN1, "25.11.2026"],
             [INV2, "Printer", "Import Model B", SN2, None]])
code, loc = upload(s, "/qurilmalar/import", data)
check("2a. Qurilmalar import (EN sarlavha)", code == 302 and "kind=error" not in loc and "2 ta qo'shildi" in loc, loc)
con = db()
q1 = con.execute("SELECT id, status, berilgan_sana FROM qurilmalar WHERE inventar_raqami=?", (INV1,)).fetchone()
q2 = con.execute("SELECT id FROM qurilmalar WHERE inventar_raqami=?", (INV2,)).fetchone()
con.close()
check("2b. Qurilmalar bazada, status 'qaytarilgan', sana o'qildi", bool(q1 and q2) and q1[1] == "qaytarilgan" and str(q1[2]).startswith("2026-11-25"), str(q1))
code, loc = upload(s, "/qurilmalar/import", xlsx(["Inventar raqami", "Turi", "Modeli", "Seria raqami"],
                                                    [[INV1 + "-X", "PC", "M", SN2]]))
check("2c. Boshqa qurilmaning seria raqami -> xato", "kind=error" in loc and SN2 in loc, loc[:140])
r = s.get(BASE + "/qurilmalar/excel", params={"f0": f"IMPX-{run}"})
ws = load_workbook(io.BytesIO(r.content)).active
check("2d. Qurilmalar eksporti (filtr bilan)", r.status_code == 200 and ws.max_row == 3, f"qatorlar={ws.max_row - 1}")

# ---------- 3. Qurilmalar tarixi: import ----------
data = xlsx(["Inventar raqami", "Amal", "Tabel raqami", "Vaqt", "Izoh"],
            [[INV1, "Berish", T1, "26.11.2026 09:00", "Import berish"],
             [INV1, "Qaytarish", None, "26.11.2026 18:00", "Import qaytarish"],
             [INV2, "Hisobdan chiqarish", None, "27.11.2026 10:00", None],
             [INV2, "Qaytarish", None, "28.11.2026 10:00", "Tiklandi"]])
code, loc = upload(s, "/taqsimot/tarix/import", data)
check("3a. Tarix import (berish, qaytarish, hisob, tiklash)", "kind=error" not in loc and "4 ta amal" in loc, loc)
con = db()
st1 = con.execute("SELECT status FROM qurilmalar WHERE inventar_raqami=?", (INV1,)).fetchone()[0]
st2 = con.execute("SELECT status FROM qurilmalar WHERE inventar_raqami=?", (INV2,)).fetchone()[0]
n2 = con.execute("SELECT COUNT(*) FROM taqsimotlar WHERE qurilma_id=?", (q2[0],)).fetchone()[0]
con.close()
check("3b. Holatlar to'g'ri (qaytarilgan / tiklangan, 2 yozuv)", st1 == "qaytarilgan" and st2 == "qaytarilgan" and n2 == 2, f"{st1} {st2} {n2}")
code, loc = upload(s, "/taqsimot/tarix/import", xlsx(["Inventar raqami", "Amal", "Vaqt"],
                                                       [[INV1, "Qaytarish", "29.11.2026 10:00"]]))
check("3c. Berilmagan qurilmani qaytarish -> xato", "kind=error" in loc and "berilmagan" in loc, loc[:140])
code, loc = upload(s, "/taqsimot/tarix/import", xlsx(["Inventar raqami", "Amal", "Tabel raqami", "Vaqt"],
                                                       [[INV1, "Berish", T1, "01.01.2020 10:00"]]))
check("3d. Oxirgi yozuvdan oldingi vaqt -> xato", "kind=error" in loc and "oldin" in loc, loc[:140])

# ---------- 4. Foydalanuvchilar (admin): import / eksport ----------
data = xlsx(["Login", "Parol", "Ism familiyasi", "Rol", "Izoh"],
            [[LOGIN, "imp12345", "Import User", "user", "Importdan"]])
code, loc = upload(s, "/admin/users/import", data)
check("4a. Foydalanuvchi import", "kind=error" not in loc and "1 ta qo'shildi" in loc, loc)
s2 = requests.Session()
r = s2.post(BASE + "/login", data={"login": LOGIN, "password": "imp12345"}, allow_redirects=False)
check("4b. Import qilingan foydalanuvchi kira oladi", r.status_code == 302 and "/login" not in r.headers.get("Location", ""), r.headers.get("Location"))
code, loc = upload(s, "/admin/users/import", xlsx(["Login", "Ism familiyasi"], [[LOGIN + "x", "Parolsiz"]]))
check("4c. Yangi foydalanuvchi parolsiz -> xato", "kind=error" in loc and "parol" in loc.lower(), loc[:140])
r = s.get(BASE + "/admin/users/excel")
content = r.content
ws = load_workbook(io.BytesIO(content)).active
logins = [ws.cell(i, 1).value for i in range(2, ws.max_row + 1)]
check("4d. Foydalanuvchilar eksporti, parol/xesh yo'q", LOGIN in logins and b"scrypt" not in content and "Parol" not in [c.value for c in ws[1]], str(logins[:5]))
r = s2.post(BASE + "/xodimlar/import", files={"file": ("a.xlsx", data)}, allow_redirects=False)
check("4e. Huquqsiz foydalanuvchi import qila olmaydi (403)", r.status_code == 403, str(r.status_code))

# ---------- Tozalash ----------
con = db()
tids = [t[0] for t in con.execute("SELECT id FROM taqsimotlar WHERE qurilma_id IN (?, ?) ORDER BY id DESC", (q1[0], q2[0]))]
uid = con.execute("SELECT id FROM users WHERE login=?", (LOGIN,)).fetchone()
con.close()
for tid in tids:
    s.post(BASE + f"/taqsimot/{tid}/delete", allow_redirects=False)
for qid in (q1[0], q2[0]):
    s.post(BASE + f"/qurilmalar/{qid}/delete", allow_redirects=False)
for xid in (x1[0], x2[0]):
    s.post(BASE + f"/xodimlar/{xid}/delete", allow_redirects=False)
if uid:
    s.post(BASE + f"/admin/users/{uid[0]}/delete", allow_redirects=False)
con = db()
left = (con.execute("SELECT COUNT(*) FROM qurilmalar WHERE inventar_raqami LIKE ?", (f"IMPX-{run}%",)).fetchone()[0]
        + con.execute("SELECT COUNT(*) FROM xodimlar WHERE tabel_raqami IN (?, ?)", (T1, T2)).fetchone()[0]
        + con.execute("SELECT COUNT(*) FROM users WHERE login=?", (LOGIN,)).fetchone()[0])
con.close()
check("Tozalash: test yozuvlari o'chirildi", left == 0, f"qolgan={left}")

print()
print("NATIJALAR:", "BARCHA O'TDI" if all(results) else f"{results.count(False)} ta MAG'LUB")
sys.exit(0 if all(results) else 1)
