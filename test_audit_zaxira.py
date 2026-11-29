"""Audit jurnali va zaxira nusxa (olish, yuklab olish, tiklash, avtomatik) testlari.

Ishlab turgan serverga so'rov yuboradi (BASE). Server bilan bir xil DATA_DIR / DATABASE_URL bilan
ishga tushiring — testlar bazani va DATA_DIR/backups papkasini ham tekshiradi.
DIQQAT: test bazani zaxiradan TIKLAYDI va barcha sessiyalarni bekor qiladi — faqat sinov nusxasida
ishga tushiring (haqiqiy bazada emas).
"""
import gzip
import io
import json
import os
import sys
import time
from datetime import datetime, timedelta
from urllib.parse import unquote

import requests

import csrf_helper  # noqa: F401 — POST so'rovlarga CSRF tokeni (brauzerdagi kabi)

import testdb

BASE = "http://127.0.0.1:8000"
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


def audit_rows(amal, nomi_like=None, after_id=0):
    sql = "SELECT id, user_login, obyekt, obyekt_id, nomi, ozgarishlar FROM audit_jurnali WHERE amal=? AND id>?"
    args = [amal, after_id]
    if nomi_like:
        sql += " AND nomi LIKE ?"
        args.append(f"%{nomi_like}%")
    con = testdb.connect()
    try:
        return con.execute(sql + " ORDER BY id", args).fetchall()
    finally:
        con.close()


def last_id():
    return one("SELECT COALESCE(MAX(id), 0) FROM audit_jurnali")[0]


def login(password="admin", user="admin"):
    s = requests.Session()
    r = s.post(BASE + "/login", data={"login": user, "password": password}, allow_redirects=False)
    return s, r


run = int(time.time() * 1000) % 10**9
TABEL = str(run % 9000 + 1000)
INV, SN = f"AU{run}", f"AUSN{run}"
DATA_DIR = os.environ.get("DATA_DIR") or os.path.dirname(os.path.abspath(__file__))
BACKUPS = os.path.join(DATA_DIR, "backups")

start = last_id()
admin, r = login()
check("Admin login", r.status_code == 302)

# ===================== 1. Kirish / chiqish =====================
check("1a. Kirish yozildi", any(row[1] == "admin" for row in audit_rows("kirish", "admin", start)))
bad, r = login("noto'g'ri-parol")
check("1b. Muvaffaqiyatsiz kirish yozildi", any(row[4] == "admin" for row in audit_rows("kirish_xato", "admin", start)))
admin, r = login()  # urinishlar hisoblagichini tiklash

# ===================== 2. Xodim: qo'shish / o'zgartirish =====================
mark = last_id()
admin.post(BASE + "/xodimlar/create", data={"tabel_raqami": TABEL, "ism_familiyasi": "Audit Testov",
           "bo_lim_kodi": "AU", "bo_lim_nomi": "Audit bo'limi"}, allow_redirects=False)
xid = one("SELECT id FROM xodimlar WHERE tabel_raqami=?", TABEL)[0]
rows = audit_rows("qoshish", "Audit Testov", mark)
ch = json.loads(rows[0][5]) if rows else {}
check("2a. Xodim qo'shilgani yozildi", rows and rows[0][2] == "xodim" and rows[0][3] == xid and rows[0][1] == "admin",
      str(rows))
check("2b. Yangi qiymatlar saqlangan", ch.get("ism_familiyasi") == [None, "Audit Testov"] and "created_by" not in ch, str(ch))

mark = last_id()
admin.post(BASE + f"/xodimlar/{xid}/update", data={"tabel_raqami": TABEL, "ism_familiyasi": "Audit Testov",
           "telefon": "+998 90 000 00 01", "bo_lim_kodi": "AU", "bo_lim_nomi": "Audit bo'limi"}, allow_redirects=False)
rows = audit_rows("ozgartirish", "Audit Testov", mark)
ch = json.loads(rows[0][5]) if rows else {}
check("2c. Faqat o'zgargan maydon yozildi (eski -> yangi)", ch == {"telefon": [None, "+998 90 000 00 01"]}, str(ch))
mark = last_id()
admin.post(BASE + f"/xodimlar/{xid}/update", data={"tabel_raqami": TABEL, "ism_familiyasi": "Audit Testov",
           "telefon": "+998 90 000 00 01", "bo_lim_kodi": "AU", "bo_lim_nomi": "Audit bo'limi"}, allow_redirects=False)
check("2d. O'zgarishsiz saqlash yozilmaydi", not audit_rows("ozgartirish", "Audit Testov", mark))

# ===================== 3. Qurilma, berish, qaytarish =====================
mark = last_id()
admin.post(BASE + "/qurilmalar/create", data={"turi": "Notebook", "modeli": "AuditBook", "seria_raqami": SN,
           "inventar_raqami": INV}, allow_redirects=False)
qid = one("SELECT id FROM qurilmalar WHERE inventar_raqami=?", INV)[0]
check("3a. Qurilma qo'shilgani yozildi", bool(audit_rows("qoshish", INV, mark)))

mark = last_id()
admin.post(BASE + "/taqsimot/berish", data={"xodim_id": xid, "qurilma_id": qid, "vaqt": "2026-03-01T10:00:00",
           "izoh": "audit test"}, allow_redirects=False)
rows = audit_rows("berish", INV, mark)
ch = json.loads(rows[0][5]) if rows else {}
check("3b. Berish yozildi (xodim, vaqt, status)",
      rows and rows[0][2] == "qurilma" and rows[0][3] == qid and ch.get("xodim") == [None, f"{TABEL} Audit Testov"]
      and ch.get("status") == ["qaytarilgan", "berilgan"] and ch.get("vaqt") == [None, "2026-03-01 10:00:00"], str(ch))
check("3c. Status o'zgarishi alohida qurilma yozuvi sifatida takrorlanmaydi",
      not audit_rows("ozgartirish", INV, mark), str(audit_rows("ozgartirish", INV, mark)))
tid = one("SELECT MAX(id) FROM taqsimotlar WHERE qurilma_id=?", qid)[0]
mark = last_id()
admin.post(BASE + f"/taqsimot/{tid}/qaytarish", data={"vaqt": "2026-03-05T09:00:00"}, allow_redirects=False)
rows = audit_rows("qaytarish", INV, mark)
ch = json.loads(rows[0][5]) if rows else {}
check("3d. Qaytarish yozildi", rows and ch.get("status") == ["berilgan", "qaytarilgan"], str(ch))

# ===================== 4. Sozlamalar (parol yashiriladi) =====================
old_org = (one("SELECT qiymat FROM sozlamalar WHERE kalit='org_nomi'") or [""])[0] or ""
mark = last_id()
admin.post(BASE + "/admin/sozlamalar", data={"org_nomi": f"Audit MChJ {run}"}, allow_redirects=False)
rows = audit_rows("ozgartirish", None, mark)
soz = [r_ for r_ in rows if r_[2] == "sozlama"]
check("4a. Sozlama o'zgarishi yozildi", soz and json.loads(soz[0][5]).get("org_nomi") == [old_org, f"Audit MChJ {run}"],
      str(soz))
mark = last_id()
admin.post(BASE + "/admin/sozlamalar/ldap", data={"ldap_server": "ldap://127.0.0.1:1", "ldap_bind_parol": "MaxfiyParol1",
                                                     "ldap_sert_tekshir": "1", "ldap_avto": "1"},
           allow_redirects=False)
txt = " ".join((r_[5] or "") for r_ in audit_rows("ozgartirish", None, mark))
check("4b. LDAP paroli jurnalga yozilmaydi", "MaxfiyParol1" not in txt and "ldap_bind_parol" in txt, txt[:200])

# ===================== 5. Audit sahifasi =====================
r = admin.get(BASE + "/admin/audit")
check("5a. Audit sahifasi ochiladi", r.status_code == 200 and "table-audit" in r.text)
r = admin.get(BASE + "/admin/audit", params={"f5": INV, "f3": "Berish"})
check("5b. Filtr (nomi + amal)", INV in r.text and "Qaytarish" not in r.text.split("<tbody>")[1], "")
r = admin.get(BASE + "/admin/audit", params={"obyekt": "qurilma", "oid": qid})
body = r.text.split("<tbody>")[1] if "<tbody>" in r.text else ""
# (SQLite o'chirilgan qurilmaning ID sini qayta berishi mumkin — shuning uchun shu qurilma nomi bo'yicha sanaymiz)
mine = [tr for tr in body.split("<tr>") if INV in tr]
check("5c. Bitta qurilma tarixi", len(mine) == 3 and "Audit Testov" in body
      and all(f"/q/{qid}" in tr for tr in body.split("<tr>")[1:]), str(len(mine)))
r = admin.get(BASE + "/admin/audit/excel", params={"f5": INV})
check("5d. Excel eksport", r.status_code == 200 and r.content[:2] == b"PK")
r = admin.get(BASE + "/admin/audit", params={"f6": "+998 90 000 00 01"})
check("5e. O'zgarishlar ichidan qidirish", "Audit Testov" in r.text)

uname = f"au{run}"
admin.post(BASE + "/admin/users/create", data={"login": uname, "password": "aud12345x", "role": "user"},
           allow_redirects=False)
u = requests.Session()
u.post(BASE + "/login", data={"login": uname, "password": "aud12345x"}, allow_redirects=False)
check("5f. Oddiy foydalanuvchi audit va zaxira sahifalarini ocholmaydi",
      u.get(BASE + "/admin/audit", allow_redirects=False).status_code == 403
      and u.get(BASE + "/admin/zaxira", allow_redirects=False).status_code == 403
      and u.post(BASE + "/admin/zaxira/create", allow_redirects=False).status_code == 403)
txt = " ".join((r_[5] or "") for r_ in audit_rows("qoshish", uname, 0) if r_[2] == "foydalanuvchi")
check("5g. Foydalanuvchi yaratilgani yozildi, parol xeshisiz", uname in txt and "scrypt" not in txt and "password" not in txt, txt[:150])

# ===================== 6. Zaxira olish va yuklab olish =====================
before = set(os.listdir(BACKUPS)) if os.path.isdir(BACKUPS) else set()
r = admin.post(BASE + "/admin/zaxira/create", allow_redirects=False)
new = sorted(set(os.listdir(BACKUPS)) - before) if os.path.isdir(BACKUPS) else []
name = next((n for n in new if n.endswith("_manual.json.gz")), None)
check("6a. Zaxira fayli yaratildi", r.status_code == 302 and name is not None, f"{loc(r)} {new}")
r = admin.get(BASE + "/admin/zaxira")
check("6b. Ro'yxatda ko'rinadi", r.status_code == 200 and (name or "?") in r.text)
r = admin.get(BASE + f"/admin/zaxira/{name}/download")
lines = gzip.decompress(r.content).decode("utf-8").splitlines() if r.status_code == 200 else []
head = json.loads(lines[0]) if lines else {}
check("6c. Yuklab olingan fayl: format, jadvallar, oxiri",
      head.get("format") == "it-qurilmalar-zaxira" and '{"table": "xodimlar"' in "\n".join(lines)
      and '"end"' in lines[-1], str(head)[:120])
backup_bytes = r.content
check("6d. Zaxira olish jurnalga yozildi", bool(audit_rows("zaxira", name, 0)))
r = admin.get(BASE + "/admin/zaxira/..%2F..%2Fit_hisobot.db/download", allow_redirects=False)
check("6e. Boshqa fayllarni yuklab bo'lmaydi", r.status_code in (302, 404) and b"SQLite" not in r.content,
      str(r.status_code))

# ===================== 7. Tiklash =====================
# Zaxiradan keyingi o'zgarishlar: sozlama va yangi xodim
admin.post(BASE + "/admin/sozlamalar", data={"org_nomi": "Zaxiradan keyin"}, allow_redirects=False)
TABEL2 = str((run + 1) % 9000 + 1000)
admin.post(BASE + "/xodimlar/create", data={"tabel_raqami": TABEL2, "ism_familiyasi": "Keyingi Xodim",
           "bo_lim_kodi": "AU", "bo_lim_nomi": "Audit bo'limi"}, allow_redirects=False)
check("7a. Zaxiradan keyingi xodim bor", one("SELECT 1 FROM xodimlar WHERE tabel_raqami=?", TABEL2) is not None)

r = admin.post(BASE + f"/admin/zaxira/{name}/restore", data={}, allow_redirects=False)
check("7b. Tasdiqsiz tiklanmaydi", "kind=error" in loc(r)
      and one("SELECT 1 FROM xodimlar WHERE tabel_raqami=?", TABEL2) is not None, loc(r))
before = set(os.listdir(BACKUPS))
r = admin.post(BASE + f"/admin/zaxira/{name}/restore", data={"tasdiq": "1"}, allow_redirects=False)
check("7c. Tiklashdan so'ng login sahifasiga", r.status_code == 302 and "/login?restored=1" in loc(r), loc(r))
check("7d. Zaxiradan keyingi xodim yo'q, oldingisi bor",
      one("SELECT 1 FROM xodimlar WHERE tabel_raqami=?", TABEL2) is None
      and one("SELECT 1 FROM xodimlar WHERE tabel_raqami=?", TABEL) is not None)
check("7e. Sozlama qaytdi", (one("SELECT qiymat FROM sozlamalar WHERE kalit='org_nomi'") or [""])[0] == f"Audit MChJ {run}")
pre = sorted(n for n in set(os.listdir(BACKUPS)) - before if n.endswith("_pre-restore.json.gz"))
check("7f. Tiklashdan oldingi holat zaxirasi olindi", len(pre) == 1, str(pre))
check("7g. Eski sessiya bekor qilindi", admin.get(BASE + "/admin", allow_redirects=False).status_code == 302
      and u.get(BASE + "/dashboard", allow_redirects=False).status_code == 302)
check("7h. Audit jurnali saqlanib qoldi (zaxiradan keyingi yozuvlar ham)",
      bool(audit_rows("qoshish", "Keyingi Xodim", 0)) and bool(audit_rows("zaxira_tiklash", name, 0)))
r = requests.get(BASE + "/login?restored=1")
check("7i. Login sahifasida xabar", "tiklandi" in r.text)
admin, r = login()
check("7j. Qayta kirish", r.status_code == 302)

# Yangi ID lar to'qnashmaydi (PostgreSQL sequence va h.k.)
r = admin.post(BASE + "/xodimlar/create", data={"tabel_raqami": str((run + 2) % 9000 + 1000), "ism_familiyasi": "Yangi ID",
               "bo_lim_kodi": "AU", "bo_lim_nomi": "Audit bo'limi"}, allow_redirects=False)
check("7k. Tiklangandan keyin yangi yozuv qo'shiladi", "kind=error" not in loc(r), loc(r))

# ===================== 8. Fayldan tiklash =====================
r = admin.post(BASE + "/admin/zaxira/upload", data={"tasdiq": "1"},
               files={"fayl": ("x.json.gz", gzip.compress(b'{"hello": 1}\n'), "application/gzip")}, allow_redirects=False)
check("8a. Noto'g'ri fayl rad etiladi", "kind=error" in loc(r) and "zaxira nusxasi emas" in loc(r), loc(r))
r = admin.post(BASE + "/admin/zaxira/upload", data={"tasdiq": "1"},
               files={"fayl": ("x.json.gz", b"not gzip at all", "application/gzip")}, allow_redirects=False)
check("8b. Gzip bo'lmagan fayl rad etiladi", "kind=error" in loc(r), loc(r))
broken = gzip.compress(b"\n".join(gzip.decompress(backup_bytes).split(b"\n")[:-2]) + b"\n")
r = admin.post(BASE + "/admin/zaxira/upload", data={"tasdiq": "1"},
               files={"fayl": ("x.json.gz", broken, "application/gzip")}, allow_redirects=False)
check("8c. Oxiri kesilgan fayl rad etiladi", "kind=error" in loc(r), loc(r))
check("8d. Xatolarda ma'lumot o'zgarmadi", admin.get(BASE + "/admin", allow_redirects=False).status_code == 200)

pre_bytes = open(os.path.join(BACKUPS, pre[0]), "rb").read() if pre else b""
r = admin.post(BASE + "/admin/zaxira/upload", data={"tasdiq": "1"},
               files={"fayl": ("oldingi.json.gz", pre_bytes, "application/gzip")}, allow_redirects=False)
check("8e. Yuklangan fayldan tiklash", "/login?restored=1" in loc(r)
      and one("SELECT 1 FROM xodimlar WHERE tabel_raqami=?", TABEL2) is not None, loc(r))
admin, r = login()

# ===================== 9. Avtomatik zaxira va jurnal muddati =====================
r = admin.post(BASE + "/admin/zaxira/sozlamalar", data={"zaxira_avto": "1", "zaxira_soat": "0", "zaxira_saqlash": "3",
               "audit_saqlash_kun": "0"}, allow_redirects=False)
check("9a. Avto sozlamalar saqlandi", "kind=error" not in loc(r)
      and (one("SELECT qiymat FROM sozlamalar WHERE kalit='zaxira_saqlash'") or [""])[0] == "3")
today = datetime.now().strftime("%Y%m%d")
ok = False
for _ in range(20):
    if any(n.startswith(f"it_zaxira_{today}_") and n.endswith("_auto.json.gz") for n in os.listdir(BACKUPS)):
        ok = True
        break
    time.sleep(0.5)
check("9b. Bugungi avtomatik zaxira olindi (server fon jarayoni)", ok)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from app import backup  # noqa: E402

for d in range(5):
    backup.auto_tick(datetime(2031, 1, 1 + d, 12, 0, 0))
autos = [z.name for z in backup.list_backups() if z.kind == "auto"]
check("9c. Faqat oxirgi 3 ta avtomatik zaxira qoladi", len(autos) == 3 and autos[0].startswith("it_zaxira_20310105"),
      str(autos))
backup.auto_tick(datetime(2031, 1, 5, 18, 0, 0))
check("9d. Bir kunda ikkinchi marta olinmaydi", len([z for z in backup.list_backups() if z.kind == "auto"]) == 3)
admin.post(BASE + "/admin/zaxira/sozlamalar", data={"zaxira_avto": "1", "zaxira_soat": "23", "zaxira_saqlash": "3",
           "audit_saqlash_kun": "30"}, allow_redirects=False)
n_before = len(backup.list_backups())
backup.auto_tick(datetime(2031, 2, 1, 5, 0, 0))
check("9f. Soat 23 dan oldin (05:00) zaxira olinmaydi", len(backup.list_backups()) == n_before)
con = testdb.connect()
con.execute("INSERT INTO audit_jurnali (vaqt, amal, obyekt, nomi) VALUES (?, ?, ?, ?)",
            ("2000-01-01 00:00:00", "kirish", "foydalanuvchi", f"eski{run}"))
con.commit()
con.close()
backup.auto_tick(datetime.now() + timedelta(minutes=1))
check("9g. Muddati o'tgan audit yozuvlari o'chirildi", not audit_rows("kirish", f"eski{run}", 0))

# ===================== Tozalash =====================
admin.post(BASE + "/admin/zaxira/sozlamalar", data={"zaxira_avto": "1", "zaxira_soat": "2", "zaxira_saqlash": "14",
           "audit_saqlash_kun": "0"}, allow_redirects=False)
for z in backup.list_backups():
    if z.name.startswith("it_zaxira_2031"):
        admin.post(BASE + f"/admin/zaxira/{z.name}/delete", allow_redirects=False)
check("Tozalash: sinov zaxiralari o'chirildi", not any(z.name.startswith("it_zaxira_2031") for z in backup.list_backups()))
for (t_id,) in testdb.connect().execute("SELECT id FROM taqsimotlar WHERE qurilma_id=? ORDER BY id DESC", (qid,)).fetchall():
    admin.post(BASE + f"/taqsimot/{t_id}/delete", allow_redirects=False)
admin.post(BASE + f"/qurilmalar/{qid}/delete", allow_redirects=False)
for tb in (TABEL, TABEL2, str((run + 2) % 9000 + 1000)):
    row = one("SELECT id FROM xodimlar WHERE tabel_raqami=?", tb)
    if row:
        admin.post(BASE + f"/xodimlar/{row[0]}/delete", allow_redirects=False)
row = one("SELECT id FROM users WHERE login=?", uname)
if row:
    admin.post(BASE + f"/admin/users/{row[0]}/delete", allow_redirects=False)
admin.post(BASE + "/admin/sozlamalar", data={"org_nomi": old_org}, allow_redirects=False)
admin.post(BASE + "/admin/sozlamalar/ldap", data={"ldap_server": "", "ldap_bind_parol_tozala": "1",
           "ldap_sert_tekshir": "1", "ldap_avto": "1"}, allow_redirects=False)

passed = sum(bool(x) for x in results)
print(f"\n{passed}/{len(results)} passed")
sys.exit(0 if passed == len(results) else 1)
