"""Qo'shimcha maydonlar, qurilma turlari va logotip testlari.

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


run = int(time.time() * 1000) % 10**9
F_MAC, F_SANA, F_SON = f"MAC {run}", f"Kafolat {run}", f"Narxi {run}"
INV1, INV2 = f"MF{run}a", f"MF{run}b"
TURI, TURI2 = f"Tur{run}", f"Tur{run}x"

admin = requests.Session()
r = admin.post(BASE + "/login", data={"login": "admin", "password": "admin"}, allow_redirects=False)
check("Admin login", r.status_code == 302)

# ===================== 1. Maydonlar yaratish =====================
for nomi, turi in ((F_MAC, "matn"), (F_SANA, "sana"), (F_SON, "son")):
    r = admin.post(BASE + "/admin/maydonlar/create", data={"nomi": nomi, "turi": turi}, allow_redirects=False)
check("1a. Uchta maydon yaratildi", all(one("SELECT 1 FROM qurilma_maydonlari WHERE nomi=?", n) for n in (F_MAC, F_SANA, F_SON)))
mid = {n: one("SELECT id FROM qurilma_maydonlari WHERE nomi=?", n)[0] for n in (F_MAC, F_SANA, F_SON)}
r = admin.post(BASE + "/admin/maydonlar/create", data={"nomi": F_MAC.lower(), "turi": "matn"}, allow_redirects=False)
check("1b. Takroriy nom rad etiladi (katta-kichik harfsiz)", "kind=error" in loc(r), loc(r))
r = admin.post(BASE + "/admin/maydonlar/create", data={"nomi": "Modeli", "turi": "matn"}, allow_redirects=False)
check("1c. Standart ustun nomi rad etiladi", "kind=error" in loc(r), loc(r))
r = admin.post(BASE + "/admin/maydonlar/create", data={"nomi": "X" + str(run), "turi": "rasm"}, allow_redirects=False)
check("1d. Noto'g'ri tur rad etiladi", "kind=error" in loc(r), loc(r))

# ===================== 2. Qurilma + qiymatlar =====================
form = {"turi": TURI, "modeli": "M1", "seria_raqami": f"SN{INV1}", "inventar_raqami": INV1,
        f"m_{mid[F_MAC]}": "AA:BB:CC:DD:EE:01", f"m_{mid[F_SANA]}": "2027-03-31", f"m_{mid[F_SON]}": "1 250,50"}
r = admin.post(BASE + "/qurilmalar/create", data=form, allow_redirects=False)
qid = one("SELECT id FROM qurilmalar WHERE inventar_raqami=?", INV1)
check("2a. Qurilma qo'shimcha qiymatlar bilan yaratildi", qid is not None and "kind=error" not in loc(r), loc(r))
qid = qid[0] if qid else 0
vals = dict(testdb.connect().execute("SELECT maydon_id, qiymat FROM qurilma_qiymatlari WHERE qurilma_id=?", (qid,)).fetchall())
check("2b. Qiymatlar normallashtirildi (sana ISO, son)", vals.get(mid[F_SANA]) == "2027-03-31" and vals.get(mid[F_SON]) == "1250.5"
      and vals.get(mid[F_MAC]) == "AA:BB:CC:DD:EE:01", str(vals))
bad = dict(form, inventar_raqami=INV2, seria_raqami=f"SN{INV2}", **{f"m_{mid[F_SON]}": "abc"})
r = admin.post(BASE + "/qurilmalar/create", data=bad, allow_redirects=False)
check("2c. Noto'g'ri son -> xato, qurilma yaratilmaydi", "kind=error" in loc(r) and one("SELECT 1 FROM qurilmalar WHERE inventar_raqami=?", INV2) is None, loc(r))
bad = dict(form, inventar_raqami=INV2, seria_raqami=f"SN{INV2}", **{f"m_{mid[F_SANA]}": "31-31-2027"})
r = admin.post(BASE + "/qurilmalar/create", data=bad, allow_redirects=False)
check("2d. Noto'g'ri sana -> xato", "kind=error" in loc(r) and F_SANA in loc(r), loc(r))

# ===================== 3. Jadval, filtr, karta =====================
r = admin.get(BASE + "/qurilmalar?f0=" + INV1)
check("3a. Jadvalda ustun va qiymatlar", F_MAC in r.text and "AA:BB:CC:DD:EE:01" in r.text and "31.03.2027" in r.text)
names = [m for m, in testdb.connect().execute("SELECT nomi FROM qurilma_maydonlari ORDER BY tartib, id")]
i_mac, i_sana = 8 + names.index(F_MAC), 8 + names.index(F_SANA)
r = admin.get(BASE + f"/qurilmalar?f{i_mac}=EE:01")
check("3b. Qo'shimcha maydon bo'yicha filtr", INV1 in r.text)
r = admin.get(BASE + f"/qurilmalar?f{i_mac}=ZZ-yoq-{run}")
check("3c. Mos kelmasa — topilmaydi", INV1 not in r.text)
r = admin.get(BASE + f"/qurilmalar?f{i_sana}=03.2027")
check("3d. Sana maydoni dd.mm.yyyy bo'yicha filtr", INV1 in r.text)
r = admin.get(BASE + f"/q/{qid}")
check("3e. Qurilma kartasida qiymatlar", "AA:BB:CC:DD:EE:01" in r.text and "31.03.2027" in r.text and F_SON in r.text)

# ===================== 4. Tahrirlash (tozalash ham) =====================
form_u = {"turi": TURI, "modeli": "M1 O'Reilly \"Pro\"", "seria_raqami": f"SN{INV1}", "inventar_raqami": INV1,
          f"m_{mid[F_MAC]}": "", f"m_{mid[F_SANA]}": "15.04.2028", f"m_{mid[F_SON]}": "99"}
r = admin.post(BASE + f"/qurilmalar/{qid}/update", data=form_u, allow_redirects=False)
vals = dict(testdb.connect().execute("SELECT maydon_id, qiymat FROM qurilma_qiymatlari WHERE qurilma_id=?", (qid,)).fetchall())
check("4a. Yangilash: bo'sh qiymat o'chadi, sana dd.mm.yyyy qabul qilinadi",
      mid[F_MAC] not in vals and vals.get(mid[F_SANA]) == "2028-04-15" and vals.get(mid[F_SON]) == "99", str(vals))
r = admin.get(BASE + "/qurilmalar?f0=" + INV1)
check("4b. Qo'shtirnoqli model nomi tugmani buzmaydi (data-atribut)", 'data-modeli="M1 O&#39;Reilly &#34;Pro&#34;"' in r.text)

# ===================== 5. Excel =====================
r = admin.get(BASE + "/qurilmalar/excel?f0=" + INV1)
ws = load_workbook(io.BytesIO(r.content)).active
hdr = [c.value for c in ws[1]]
row = [c.value for c in ws[2]]
check("5a. Eksportda qo'shimcha ustunlar", F_SANA in hdr and row[hdr.index(F_SANA)] == "15.04.2028", str(hdr[-3:]))
r = admin.get(BASE + "/qurilmalar/shablon")
hdr = [c.value for c in load_workbook(io.BytesIO(r.content)).active[1]]
check("5b. Shablonda qo'shimcha ustunlar", F_MAC in hdr and F_SON in hdr)

wb = Workbook()
ws = wb.active
ws.append(["Inventar raqami", "Turi", "Modeli", "Seria raqami", F_MAC, F_SON])
ws.append([INV1, TURI, "M1", f"SN{INV1}", "11:22:33:44:55:66", None])
ws.append([INV2, TURI, "M2", f"SN{INV2}", "77:88", 3500])
buf = io.BytesIO()
wb.save(buf)
r = admin.post(BASE + "/qurilmalar/import", files={"file": ("q.xlsx", buf.getvalue())}, allow_redirects=False)
check("5c. Import muvaffaqiyatli", "kind=error" not in loc(r), loc(r))
qid2 = (one("SELECT id FROM qurilmalar WHERE inventar_raqami=?", INV2) or [0])[0]
v1 = dict(testdb.connect().execute("SELECT maydon_id, qiymat FROM qurilma_qiymatlari WHERE qurilma_id=?", (qid,)).fetchall())
v2 = dict(testdb.connect().execute("SELECT maydon_id, qiymat FROM qurilma_qiymatlari WHERE qurilma_id=?", (qid2,)).fetchall())
check("5d. Import: mavjudiga qiymat qo'shildi, bo'sh katak o'zgartirmadi",
      v1.get(mid[F_MAC]) == "11:22:33:44:55:66" and v1.get(mid[F_SON]) == "99", str(v1))
check("5e. Import: yangi qurilma qiymatlari bilan", v2.get(mid[F_MAC]) == "77:88" and v2.get(mid[F_SON]) == "3500", str(v2))
wb = Workbook()
ws = wb.active
ws.append(["Inventar raqami", "Turi", "Modeli", "Seria raqami", F_SANA])
ws.append([INV1, TURI, "M1", f"SN{INV1}", "ertaga"])
buf = io.BytesIO()
wb.save(buf)
r = admin.post(BASE + "/qurilmalar/import", files={"file": ("q.xlsx", buf.getvalue())}, allow_redirects=False)
check("5f. Import: noto'g'ri sana -> hech narsa o'zgarmaydi", "kind=error" in loc(r) and F_SANA in loc(r), loc(r)[:120])

# ===================== 6. Qurilma turlari =====================
r = admin.get(BASE + "/admin/sozlamalar")
check("6a. Sozlamalarda turlar va maydonlar", TURI in r.text and F_MAC in r.text)
r = admin.post(BASE + "/admin/turlar/rename", data={"eski": TURI, "yangi": TURI2}, allow_redirects=False)
check("6b. Tur nomi o'zgartirildi (2 ta qurilma)", "2" in loc(r) and one("SELECT COUNT(*) FROM qurilmalar WHERE turi=?", TURI2)[0] == 2, loc(r))
r = admin.post(BASE + "/admin/turlar/rename", data={"eski": TURI2, "yangi": "  "}, allow_redirects=False)
check("6c. Bo'sh nom rad etiladi", "kind=error" in loc(r))

# ===================== 7. Logotip =====================
PNG = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
       b"\x00\x00\x00\rIDATx\x9cc\xf8\xff\xff?\x00\x05\xfe\x02\xfe\xa7\x35\x81\x84\x00\x00\x00\x00IEND\xaeB`\x82")
old_logo = one("SELECT qiymat FROM sozlamalar WHERE kalit='logo'")
r = admin.post(BASE + "/admin/sozlamalar/logo", files={"fayl": ("x.html", b"<script>alert(1)</script>", "image/png")}, allow_redirects=False)
check("7a. Rasm bo'lmagan fayl rad etiladi", "kind=error" in loc(r), loc(r))
r = admin.post(BASE + "/admin/sozlamalar/logo", files={"fayl": ("logo.png", PNG, "image/png")}, allow_redirects=False)
check("7b. PNG logotip yuklandi", "kind=error" not in loc(r), loc(r))
r = requests.get(BASE + "/logo")
check("7c. /logo ochiq va image/png", r.status_code == 200 and r.headers.get("content-type") == "image/png" and r.content == PNG)
r = requests.get(BASE + "/login")
check("7d. Login sahifasida logotip", 'class="login-logo"' in r.text)
r = admin.post(BASE + "/admin/sozlamalar", data={"org_nomi": "X"}, allow_redirects=False)
check("7e. Sozlamalarni saqlash logotipni o'chirmaydi", requests.get(BASE + "/logo").status_code == 200)
r = admin.post(BASE + "/admin/sozlamalar/logo/delete", allow_redirects=False)
check("7f. Logotip o'chirildi", requests.get(BASE + "/logo").status_code == 404)
u = requests.Session()
r = u.post(BASE + "/admin/sozlamalar/logo", files={"fayl": ("logo.png", PNG, "image/png")}, allow_redirects=False)
check("7g. Kirmagan foydalanuvchi logotip yuklay olmaydi", r.status_code == 302 and "/login" in loc(r))

# ===================== 8. Maydonni o'chirish va tozalash =====================
admin.post(BASE + f"/admin/maydonlar/{mid[F_MAC]}/delete", allow_redirects=False)
check("8a. Maydon o'chirilganda qiymatlari ham o'chadi",
      one("SELECT COUNT(*) FROM qurilma_qiymatlari WHERE maydon_id=?", mid[F_MAC])[0] == 0)
for q in (qid, qid2):
    admin.post(BASE + f"/qurilmalar/{q}/delete", allow_redirects=False)
check("8b. Qurilma o'chirilganda qiymatlari ham o'chadi",
      one("SELECT COUNT(*) FROM qurilma_qiymatlari WHERE qurilma_id IN (?, ?)", qid, qid2)[0] == 0)
for n in (F_SANA, F_SON):
    admin.post(BASE + f"/admin/maydonlar/{mid[n]}/delete", allow_redirects=False)
con = testdb.connect()
con.execute("UPDATE sozlamalar SET qiymat='' WHERE kalit='org_nomi'")
if old_logo is not None:
    con.execute("UPDATE sozlamalar SET qiymat=? WHERE kalit='logo'", old_logo)
con.commit()
con.close()
check("Tozalash", one("SELECT COUNT(*) FROM qurilma_maydonlari WHERE nomi LIKE ?", f"%{run}")[0] == 0)

passed = sum(results)
print(f"\n{passed}/{len(results)} passed")
sys.exit(0 if passed == len(results) else 1)
