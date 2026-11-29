"""Dalolatnoma (qabul qilish-topshirish akti), QR yorliqlar, qurilma kartasi va sozlamalar testlari.

Ishlab turgan serverga so'rov yuboradi (BASE) va o'zi yaratgan yozuvlarni oxirida o'chiradi.
Diqqat: haqiqiy bazada emas, nusxa yoki bo'sh bazada ishga tushiring.
"""
import os
import random
import sqlite3

import testdb
import sys
import time
from urllib.parse import unquote

import requests

import csrf_helper  # noqa: F401 — POST so'rovlarga CSRF tokeni (brauzerdagi kabi)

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
INV = f"AKT{run % 10**9}"
SN = f"SN-AKT-{run}"
tabel = None
for _ in range(50):
    t = f"{random.randint(0, 9999):04d}"
    if not one("SELECT 1 FROM xodimlar WHERE tabel_raqami=?", t):
        tabel = t
        break

admin = requests.Session()

# ===================== 1. Login'dan keyin qaytish (QR skanerlanganda) =====================
r = admin.get(BASE + "/q/1", allow_redirects=False)
check("1a. Kirmagan foydalanuvchi /q/1 -> /login?next=", r.status_code == 302 and loc(r) == "/login?next=/q/1", loc(r))
r = admin.post(BASE + "/login", data={"login": "admin", "password": "admin", "next": "/q/1"}, allow_redirects=False)
check("1b. Logindan keyin next sahifaga", r.status_code == 302 and loc(r) == "/q/1", loc(r))
r = requests.post(BASE + "/login", data={"login": "admin", "password": "admin", "next": "//evil.example"}, allow_redirects=False)
check("1c. Tashqi next e'tiborsiz qoldiriladi", r.status_code == 302 and "evil" not in loc(r), loc(r))

# ===================== 2. Test ma'lumotlari: xodim, qurilma, berish =====================
admin.post(BASE + "/xodimlar/create", data={"tabel_raqami": tabel, "ism_familiyasi": "Akt Testov",
           "bo_lim_kodi": "T1", "bo_lim_nomi": "Test bo'limi"}, allow_redirects=False)
xid = one("SELECT id FROM xodimlar WHERE tabel_raqami=?", tabel)[0]
admin.post(BASE + "/qurilmalar/create", data={"turi": "Notebook", "modeli": "AktBook 1", "seria_raqami": SN,
           "inventar_raqami": INV}, allow_redirects=False)
qid = one("SELECT id FROM qurilmalar WHERE inventar_raqami=?", INV)[0]
check("2a. Xodim va qurilma yaratildi", bool(xid and qid))

r = admin.post(BASE + "/taqsimot/berish", data={"xodim_id": xid, "qurilma_id": qid, "vaqt": "2026-01-15T10:00:00",
               "next": "/taqsimot/tarix"}, allow_redirects=False)
tid = one("SELECT MAX(id) FROM taqsimotlar WHERE qurilma_id=?", qid)[0]
check("2b. Berishdan keyin akt= havola parametri", f"akt={tid}" in loc(r), loc(r))
r = admin.get(BASE + "/taqsimot/tarix?msg=ok&akt=" + str(tid))
check("2c. Tarix sahifasida dalolatnoma taklifi", "akt-prompt" in r.text and f"/taqsimot/{tid}/dalolatnoma" in r.text)

# ===================== 3. Dalolatnoma =====================
r = admin.get(BASE + f"/taqsimot/{tid}/dalolatnoma")
check("3a. Berish dalolatnomasi", r.status_code == 200 and "foydalanish uchun topshirgani" in r.text
      and INV in r.text and SN in r.text and "Akt Testov" in r.text, str(r.status_code))
check("3b. Sana va raqam", "15.01.2026" in r.text and f"№ {tid}" in r.text)
r = admin.get(BASE + f"/xodimlar/{xid}/dalolatnoma")
check("3c. Xodimdagi barcha qurilmalar dalolatnomasi", r.status_code == 200 and INV in r.text)

r = admin.post(BASE + f"/taqsimot/{tid}/qaytarish", data={"vaqt": "2026-02-01T09:30:00", "next": "/taqsimot"},
               allow_redirects=False)
check("3d. Qaytarishdan keyin akt= parametri", f"akt={tid}" in loc(r), loc(r))
r = admin.get(BASE + f"/taqsimot/{tid}/dalolatnoma")
check("3e. Qaytarilgandan keyin — qaytarish dalolatnomasi", "qaytarib topshirgani" in r.text and "01.02.2026" in r.text)
r = admin.get(BASE + f"/taqsimot/{tid}/dalolatnoma?tur=berish")
check("3f. ?tur=berish bilan qo'lda tanlash", "foydalanish uchun topshirgani" in r.text)
r = admin.get(BASE + f"/xodimlar/{xid}/dalolatnoma", allow_redirects=False)
check("3g. Qurilmasi yo'q xodim -> xato xabari", r.status_code == 302 and "kind=error" in loc(r), loc(r))

admin.post(BASE + f"/qurilmalar/{qid}/hisobdan_chiqarish", allow_redirects=False)
hid = one("SELECT MAX(id) FROM taqsimotlar WHERE qurilma_id=?", qid)[0]
r = admin.get(BASE + f"/taqsimot/{hid}/dalolatnoma", allow_redirects=False)
check("3h. Xodimsiz yozuv (hisobdan chiqarish) -> dalolatnoma yo'q", r.status_code == 302 and "kind=error" in loc(r), loc(r))

# ===================== 4. Sozlamalar =====================
old = dict((k, v) for k, v in testdb.connect().execute("SELECT kalit, qiymat FROM sozlamalar").fetchall())
r = admin.post(BASE + "/admin/sozlamalar", data={"org_nomi": "Akt Test MChJ", "org_bolim": "IT bo'limi",
               "shahar": "Toshkent sh.", "topshiruvchi_lavozim": "Boshliq", "topshiruvchi_fio": "A. Aliyev",
               "tizim_manzili": "https://192.168.77.10/"}, allow_redirects=False)
check("4a. Sozlamalar saqlandi", "saqlandi" in loc(r) and "kind=error" not in loc(r), loc(r))
check("4b. Oxiridagi / olib tashlandi", one("SELECT qiymat FROM sozlamalar WHERE kalit='tizim_manzili'")[0] == "https://192.168.77.10")
r = admin.post(BASE + "/admin/sozlamalar", data={"tizim_manzili": "javascript:alert(1)"}, allow_redirects=False)
check("4c. Noto'g'ri manzil rad etiladi", "kind=error" in loc(r), loc(r))
r = admin.get(BASE + f"/taqsimot/{tid}/dalolatnoma?tur=berish")
check("4d. Dalolatnomada tashkilot va imzolovchi", "Akt Test MChJ" in r.text and "A. Aliyev" in r.text and "Toshkent sh." in r.text)
user_s = requests.Session()
r = user_s.get(BASE + "/admin/sozlamalar", allow_redirects=False)
check("4e. Kirmagan foydalanuvchi sozlamalarni ocha olmaydi", r.status_code == 302 and "/login" in loc(r), loc(r))

# ===================== 5. QR yorliqlar va qurilma kartasi =====================
r = admin.get(BASE + f"/qurilmalar/yorliqlar?ids={qid}")
check("5a. Bitta yorliq", r.status_code == 200 and r.text.count('class="label"') == 1 and "<svg" in r.text)
check("5b. Yorliqda sozlamadagi manzil (localhost ogohlantirishi yo'q)", "faqat shu kompyuterda" not in r.text and "Akt Test MChJ" in r.text)
import re as _re
m = _re.search(r'<div class="qr2"[^>]*><svg[^>]*viewBox="0 0 (\d+) (\d+)"', r.text)
check("5a2. Ikkinchi 'INV' QR bor va u oddiy QR (Micro QR emas — ko'p skaner o'qimaydi)",
      m is not None and int(m.group(1)) >= 25 and "INV" in r.text and 'id="inv-qr"' in r.text, m.groups() if m else None)
r = admin.get(BASE + "/qurilmalar/yorliqlar?f0=" + INV)
check("5c. Filtr bo'yicha yorliqlar", r.status_code == 200 and r.text.count('class="label"') == 1)
r = admin.get(BASE + f"/q/{qid}")
check("5d. Qurilma kartasi", r.status_code == 200 and INV in r.text and "<svg" in r.text and "qk-dl" in r.text)
for lang in ("ru", "en"):
    admin.get(BASE + f"/lang/{lang}?next=/")
    ok = all(admin.get(BASE + p).status_code == 200 for p in
             (f"/q/{qid}", f"/qurilmalar/yorliqlar?ids={qid}", f"/taqsimot/{tid}/dalolatnoma", "/admin/sozlamalar"))
    check(f"5e. Sahifalar ({lang})", ok)
admin.get(BASE + "/lang/uz?next=/")

# ===================== Tozalash =====================
con = testdb.connect()
con.execute("DELETE FROM sozlamalar")
for k, v in old.items():
    con.execute("INSERT INTO sozlamalar (kalit, qiymat) VALUES (?, ?)", (k, v))
con.commit()
con.close()
for (t_id,) in testdb.connect().execute("SELECT id FROM taqsimotlar WHERE qurilma_id=? ORDER BY id DESC", (qid,)).fetchall():
    admin.post(BASE + f"/taqsimot/{t_id}/delete", allow_redirects=False)
admin.post(BASE + f"/qurilmalar/{qid}/delete", allow_redirects=False)
admin.post(BASE + f"/xodimlar/{xid}/delete", allow_redirects=False)
check("Tozalash: test yozuvlari o'chirildi",
      one("SELECT 1 FROM qurilmalar WHERE id=?", qid) is None and one("SELECT 1 FROM xodimlar WHERE id=?", xid) is None)

passed = sum(results)
print(f"\n{passed}/{len(results)} passed")
sys.exit(0 if passed == len(results) else 1)
