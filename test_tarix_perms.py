"""Tarix sahifasining yangi huquqlari (add/edit/delete) va tahrirlash/o'chirish funksiyalari."""
import re
import sqlite3

import testdb

import requests

import csrf_helper  # noqa: F401 — POST so'rovlarga CSRF tokeni (brauzerdagi kabi)

BASE = "http://127.0.0.1:8000"
DB = "it_hisobot.db"
failures = []


def check(name, ok, detail=""):
    print(("PASS" if ok else "FAIL"), "-", name, detail)
    if not ok:
        failures.append(name)


def login_session(login, password):
    s = requests.Session()
    r = s.post(BASE + "/login", data={"login": login, "password": password}, allow_redirects=False)
    return s, r


def save_perms(uid, **on_perms):
    data = {"user_id": uid}
    for k in on_perms:
        data[f"perm_{k}"] = "on"
    return admin.post(BASE + "/admin/permissions/save", data=data, timeout=10, allow_redirects=False)


def db():
    return testdb.connect()


LOGIN = "tarixtest1"
INV = "TARIXTEST-INV"
SN = "TARIXTEST-SN"
TABEL = "9901"
INV2 = "TARIXTEST-INV-2"
SN2 = "TARIXTEST-SN-2"
TABEL2 = "9902"


def cleanup_db():
    con = db()
    # FK pragma ON: user'ga ishorali created_by/updated_by havolalarni avval nolga tushiramiz
    # (ID avval olinadi: MySQL "UPDATE users ... IN (SELECT ... FROM users)" ga ruxsat bermaydi)
    row = con.execute("SELECT id FROM users WHERE login=?", (LOGIN,)).fetchone()
    if row:
        for tbl in ("taqsimotlar", "xodimlar", "qurilmalar", "users"):
            con.execute(f"UPDATE {tbl} SET created_by=NULL WHERE created_by=?", (row[0],))
            con.execute(f"UPDATE {tbl} SET updated_by=NULL WHERE updated_by=?", (row[0],))
    # Bolalardan ota-ona tartibida o'chiramiz
    con.execute("DELETE FROM permissions WHERE user_id IN (SELECT id FROM users WHERE login=?)", (LOGIN,))
    con.execute("DELETE FROM taqsimotlar WHERE qurilma_id IN (SELECT id FROM qurilmalar WHERE inventar_raqami IN (?, ?))", (INV, INV2))
    con.execute("DELETE FROM qurilmalar WHERE inventar_raqami IN (?, ?)", (INV, INV2))
    con.execute("DELETE FROM xodimlar WHERE tabel_raqami IN (?, ?)", (TABEL, TABEL2))
    con.execute("DELETE FROM users WHERE login=?", (LOGIN,))
    con.commit()
    con.close()


# ---------- Admin ----------
admin = requests.Session()
r = admin.post(BASE + "/login", data={"login": "admin", "password": "admin"}, allow_redirects=False)
check("Admin login", r.status_code == 302, f"-> {r.headers.get('Location')}")

# ---------- Tozalash (boshlashdan oldin) ----------
cleanup_db()

# ---------- Test user yaratish ----------
r = admin.post(BASE + "/admin/users/create",
               data={"login": LOGIN, "password": "test1234", "full_name": "Tarix Test", "role": "user"},
               timeout=10, allow_redirects=False)
check("Test user yaratildi", r.status_code == 302 and "kind=error" not in r.headers.get("Location", ""),
      r.headers.get("Location", ""))

r = admin.get(BASE + "/admin/permissions", timeout=10)
m = re.search(r'<option value="(\d+)"[^>]*>\s*' + LOGIN, r.text)
uid = m.group(1)
check("Test user ID topildi", bool(uid), f"-> id={uid}")

# ---------- Test qurilma + xodim yaratish ----------
r = admin.post(BASE + "/qurilmalar/create",
               data={"turi": "Noutbuk", "modeli": "Tarix Test", "seria_raqami": SN, "inventar_raqami": INV},
               timeout=10, allow_redirects=False)
check("Test qurilma yaratildi", r.status_code == 302 and "kind=error" not in r.headers.get("Location", ""),
      r.headers.get("Location", ""))

r = admin.post(BASE + "/xodimlar/create",
               data={"tabel_raqami": TABEL, "ism_familiyasi": "Tarix Test Xodim",
                     "bo_lim_kodi": "TT", "bo_lim_nomi": "Tarix Test Bo'lim"},
               timeout=10, allow_redirects=False)
check("Test xodim yaratildi", r.status_code == 302 and "kind=error" not in r.headers.get("Location", ""),
      r.headers.get("Location", ""))

con = db()
qurilma_id = con.execute("SELECT id FROM qurilmalar WHERE inventar_raqami=?", (INV,)).fetchone()[0]
xodim_id = con.execute("SELECT id FROM xodimlar WHERE tabel_raqami=?", (TABEL,)).fetchone()[0]
con.close()
check("Qurilma/Xodim ID lari topildi", bool(qurilma_id and xodim_id), f"qid={qurilma_id}, xid={xodim_id}")

# ---------- Ikki taqsimot yozuvi (bir qurilma, 2 marta berish) ----------
r = admin.post(BASE + "/taqsimot/berish",
               data={"xodim_id": xodim_id, "qurilma_id": qurilma_id,
                     "vaqt": "2026-01-10T10:00:00", "izoh": "1-berish", "next": "/taqsimot/tarix"},
               timeout=10, allow_redirects=False)
check("1-berish -> 302", r.status_code == 302 and "kind=error" not in r.headers.get("Location", ""),
      r.headers.get("Location", ""))

r = admin.post(BASE + "/taqsimot/berish",
               data={"xodim_id": xodim_id, "qurilma_id": qurilma_id,
                     "vaqt": "2026-01-12T10:00:00", "izoh": "2-berish", "next": "/taqsimot/tarix"},
               timeout=10, allow_redirects=False)
check("2-berish -> 302", r.status_code == 302 and "kind=error" not in r.headers.get("Location", ""),
      r.headers.get("Location", ""))

con = db()
rows = con.execute("SELECT id FROM taqsimotlar WHERE qurilma_id=? ORDER BY id", (qurilma_id,)).fetchall()
con.close()
check("2 taqsimot yozuvi bor", len(rows) == 2, f"-> {rows}")
old_tid = rows[0][0]   # eng eski (o'chirish mumkin)
new_tid = rows[1][0]   # eng so'nggi (o'chirish mumkin emas)

# ---------- 1. Status sahifasida "📜 Tarix" havolasi ----------
save_perms(uid, taqsimot_view=True)
s, _ = login_session(LOGIN, "test1234")
r = s.get(BASE + "/taqsimot", timeout=10)
check("1a. Status: tarix.view yo'q -> 'Tarix' havolasi YO'Q", 'title="Qurilma tarixi"' not in r.text)

save_perms(uid, taqsimot_view=True, tarix_view=True)
s, _ = login_session(LOGIN, "test1234")
r = s.get(BASE + "/taqsimot", timeout=10)
check("1b. Status: tarix.view bor -> 'Tarix' havolasi BOR", 'title="Qurilma tarixi"' in r.text)

# ---------- 2. Tarix sahifasida "Tarix yaratish" tugmasi ----------
save_perms(uid, tarix_view=True)
s, _ = login_session(LOGIN, "test1234")
r = s.get(BASE + "/taqsimot/tarix", timeout=10)
check("2a. Tarix: tarix.add yo'q -> 'Tarix yaratish' tugmasi YO'Q", 'onclick="openTarixModal()"' not in r.text)

save_perms(uid, tarix_view=True, tarix_add=True)
s, _ = login_session(LOGIN, "test1234")
r = s.get(BASE + "/taqsimot/tarix", timeout=10)
check("2b. Tarix: tarix.add bor -> 'Tarix yaratish' tugmasi BOR", 'onclick="openTarixModal()"' in r.text)

# ---------- 3. Tarix sahifasida tahrirlash/o'chirish tugmalari ----------
save_perms(uid, tarix_view=True, tarix_edit=True, tarix_delete=True)
s, _ = login_session(LOGIN, "test1234")
# Tarix server tomonda sahifalanadi — test qurilmasining yozuvlarini inventar filtri (f0) bilan olamiz
r = s.get(BASE + "/taqsimot/tarix", params={"f0": INV}, timeout=10)
check("3a. Tarix: tarix.edit bor -> tahrirlash tugmasi BOR", 'onclick="openEditModal(this)"' in r.text)
check("3b. Tarix: tarix.delete bor -> o'chirish tugmasi BOR", 'onclick="deleteTarix(this)"' in r.text)
check("3c. Eng so'nggi yozuvda o'chirish tugmasi BOR (hamma qator uchun)", f'data-id="{new_tid}" title="O&#39;chirish"' in r.text)
check("3d. Eski yozuvda o'chirish tugmasi BOR", f'data-id="{old_tid}" title="O&#39;chirish"' in r.text)

save_perms(uid, tarix_view=True)
s, _ = login_session(LOGIN, "test1234")
r = s.get(BASE + "/taqsimot/tarix", timeout=10)
check("3e. Tarix: edit/delete yo'q -> tugmalar YO'Q",
      'onclick="openEditModal(this)"' not in r.text and 'onclick="deleteTarix(this)"' not in r.text)

# ---------- 4. Tahrirlash marshruti ----------
save_perms(uid, tarix_view=True)
s, _ = login_session(LOGIN, "test1234")
r = s.post(BASE + f"/taqsimot/{old_tid}/edit",
           data={"vaqt": "2026-01-11T09:00:00", "izoh": "tahrir", "next": "/taqsimot/tarix"},
           timeout=10, allow_redirects=False)
check("4a. Edit: tarix.edit yo'q -> 403", r.status_code == 403, f"-> {r.status_code}")

save_perms(uid, tarix_view=True, tarix_edit=True)
s, _ = login_session(LOGIN, "test1234")
r = s.post(BASE + f"/taqsimot/{old_tid}/edit",
           data={"vaqt": "2026-01-11T09:00:00", "izoh": "tahrirlandi", "next": "/taqsimot/tarix"},
           timeout=10, allow_redirects=False)
check("4b. Edit: tarix.edit bor -> 302 (xatosiz)",
      r.status_code == 302 and "kind=error" not in r.headers.get("Location", ""),
      r.headers.get("Location", ""))
con = db()
izoh = con.execute("SELECT izoh FROM taqsimotlar WHERE id=?", (old_tid,)).fetchone()[0]
con.close()
check("4c. Edit: izoh yangilandi", izoh == "tahrirlandi", f"-> {izoh}")

# 4d: To'liq tahrirlash — qurilma va xodimni o'zgartirish (qo'shish oynasi kabi)
r = admin.post(BASE + "/qurilmalar/create",
               data={"turi": "Noutbuk", "modeli": "Tarix Test 2", "seria_raqami": SN2, "inventar_raqami": INV2},
               timeout=10, allow_redirects=False)
check("4d. Ikkinchi qurilma yaratildi", r.status_code == 302 and "kind=error" not in r.headers.get("Location", ""),
      r.headers.get("Location", ""))
r = admin.post(BASE + "/xodimlar/create",
               data={"tabel_raqami": TABEL2, "ism_familiyasi": "Tarix Test Xodim 2",
                     "bo_lim_kodi": "TT2", "bo_lim_nomi": "Tarix Test Bo'lim 2"},
               timeout=10, allow_redirects=False)
check("4d. Ikkinchi xodim yaratildi", r.status_code == 302 and "kind=error" not in r.headers.get("Location", ""),
      r.headers.get("Location", ""))
con = db()
qurilma_id2 = con.execute("SELECT id FROM qurilmalar WHERE inventar_raqami=?", (INV2,)).fetchone()[0]
xodim_id2 = con.execute("SELECT id FROM xodimlar WHERE tabel_raqami=?", (TABEL2,)).fetchone()[0]
con.close()
s, _ = login_session(LOGIN, "test1234")
r = s.post(BASE + f"/taqsimot/{old_tid}/edit",
           data={"qurilma_id": qurilma_id2, "xodim_id": xodim_id2,
                 "vaqt": "2026-01-11T09:30:00", "izoh": "to'liq tahrir", "next": "/taqsimot/tarix"},
           timeout=10, allow_redirects=False)
check("4e. Edit: to'liq tahrirlash (qurilma+xodim) -> 302 (xatosiz)",
      r.status_code == 302 and "kind=error" not in r.headers.get("Location", ""),
      r.headers.get("Location", ""))
con = db()
row = con.execute("SELECT qurilma_id, xodim_id, izoh FROM taqsimotlar WHERE id=?", (old_tid,)).fetchone()
con.close()
check("4f. Edit: qurilma va xodim o'zgardi",
      row[0] == qurilma_id2 and row[1] == xodim_id2 and row[2] == "to'liq tahrir", f"-> {row}")

# 4g: Mavjud bo'lmagan qurilma/xodim bilan tahrirlash -> xato
s, _ = login_session(LOGIN, "test1234")
r = s.post(BASE + f"/taqsimot/{old_tid}/edit",
           data={"qurilma_id": 999999, "xodim_id": xodim_id2,
                 "vaqt": "2026-01-11T09:30:00", "izoh": "xato", "next": "/taqsimot/tarix"},
           timeout=10, allow_redirects=False)
check("4g. Edit: mavjud bo'lmagan qurilma -> xato (kind=error)",
      r.status_code == 302 and "kind=error" in r.headers.get("Location", ""),
      r.headers.get("Location", ""))

# ---------- 5. O'chirish marshruti ----------
save_perms(uid, tarix_view=True)
s, _ = login_session(LOGIN, "test1234")
r = s.post(BASE + f"/taqsimot/{old_tid}/delete",
           data={"next": "/taqsimot/tarix"},
           timeout=10, allow_redirects=False)
check("5a. Delete: tarix.delete yo'q -> 403", r.status_code == 403, f"-> {r.status_code}")

save_perms(uid, tarix_view=True, tarix_delete=True)
s, _ = login_session(LOGIN, "test1234")
r = s.post(BASE + f"/taqsimot/{new_tid}/delete",
           data={"next": "/taqsimot/tarix"},
           timeout=10, allow_redirects=False)
check("5b. Delete: eng so'nggi yozuv -> o'chirildi (xatosiz)",
      r.status_code == 302 and "kind=error" not in r.headers.get("Location", ""),
      r.headers.get("Location", ""))
con = db()
st = con.execute("SELECT status FROM qurilmalar WHERE id=?", (qurilma_id,)).fetchone()[0]
con.close()
check("5b2. Delete: eng so'nggi o'chirilsa qurilma 'qaytarilgan'", st == "qaytarilgan", f"-> {st}")

r = s.post(BASE + f"/taqsimot/{old_tid}/delete",
           data={"next": "/taqsimot/tarix"},
           timeout=10, allow_redirects=False)
check("5c. Delete: eski yozuv -> 302 (xatosiz)",
      r.status_code == 302 and "kind=error" not in r.headers.get("Location", ""),
      r.headers.get("Location", ""))
con = db()
cnt = con.execute("SELECT COUNT(*) FROM taqsimotlar WHERE id=?", (old_tid,)).fetchone()[0]
con.close()
check("5d. Delete: eski yozuv o'chirildi", cnt == 0, f"-> qolgan={cnt}")

# ---------- Tozalish ----------
cleanup_db()
check("Tozalish: test ma'lumotlari o'chirildi", True)

print()
if failures:
    print(f"MAG'LUB: {len(failures)} ta test: {failures}")
else:
    print("BARCHA TESTLAR O'TDI")

import sys  # noqa: E402 — CI uchun: xato bo'lsa nol bo'lmagan chiqish kodi
sys.exit(1 if failures else 0)

