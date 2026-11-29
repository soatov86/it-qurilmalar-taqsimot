"""RBAC (admin panel) funksional test."""
import re

import requests

import csrf_helper  # noqa: F401 — POST so'rovlarga CSRF tokeni (brauzerdagi kabi)

BASE = "http://127.0.0.1:8000"
results = []


def check(name, cond, extra=""):
    status = "PASS" if cond else "FAIL"
    results.append(f"[{status}] {name} {extra}")
    print(f"[{status}] {name} {extra}", flush=True)


def login(login_name, password):
    s = requests.Session()
    r = s.post(
        BASE + "/login",
        data={"login": login_name, "password": password},
        timeout=10,
        allow_redirects=False,
    )
    # Muvaffaqiyatli login har doim 302 (birinchi ruxsatli sahifaga); xato -> 200
    ok = r.status_code == 302
    return (s, ok) if ok else (None, False)


# ---------- 1. Admin login ----------
admin, ok = login("admin", "admin")
check("Admin login", ok)

# ---------- Tozalash: FAQAT bu testning o'z foydalanuvchisini (testuser) o'chirish ----------
# DIQQAT: Eski versiya BARCHA non-admin foydalanuvchilarni o'chirgan — xato!
# Endi faqat login "testuser" bo'lgan yozuv o'chiriladi.
r = admin.get(BASE + "/admin", timeout=10)
m = re.search(r'<td><strong>testuser</strong></td>(?:(?!</tr>).)*?/admin/permissions\?user_id=(\d+)', r.text, re.S)
if m:
    admin.post(BASE + f"/admin/users/{m.group(1)}/delete", timeout=10, allow_redirects=False)
r = admin.get(BASE + "/xodimlar", params={"f1": "RBAC Test", "per": 200}, timeout=10)
for tid in re.findall(r'data-id="(\d+)"\s*data-ism="RBAC Test[^"]*"', r.text):
    admin.post(BASE + f"/xodimlar/{tid}/delete", timeout=10, allow_redirects=False)

# ---------- 2. Admin panel ochiladi ----------
r = admin.get(BASE + "/admin", timeout=10)
check("GET /admin (admin)", r.status_code == 200, f"-> {r.status_code}")

# ---------- 3. Test foydalanuvchi yaratish ----------
r = admin.post(
    BASE + "/admin/users/create",
    data={"login": "testuser", "password": "test1234", "full_name": "Test User", "role": "user"},
    timeout=10,
    allow_redirects=False,
)
check(
    "POST /admin/users/create (testuser)",
    r.status_code == 302 and "kind=error" not in r.headers.get("Location", ""),
    f"-> {r.headers.get('Location')}",
)

# testuser ID ni /admin sahifasidan olamiz (login bo'yicha ANIQ — boshqa user ID si emas!)
r = admin.get(BASE + "/admin", timeout=10)
m = re.search(r'<td><strong>testuser</strong></td>(?:(?!</tr>).)*?/admin/permissions\?user_id=(\d+)', r.text, re.S)
testuser_id = m.group(1) if m else None
check("Testuser ID topildi", bool(testuser_id), f"-> id={testuser_id}")

# ---------- 4. Testuser login ----------
tu, ok = login("testuser", "test1234")
check("Testuser login", ok)

# ---------- 5. Huquqsiz foydalanuvchi: 403 ----------
r = tu.get(BASE + "/xodimlar", timeout=10)
check("GET /xodimlar (huquqsiz) -> 403", r.status_code == 403, f"-> {r.status_code}")

r = tu.get(BASE + "/qurilmalar", timeout=10)
check("GET /qurilmalar (huquqsiz) -> 403", r.status_code == 403, f"-> {r.status_code}")

r = tu.get(BASE + "/taqsimot", timeout=10)
check("GET /taqsimot (huquqsiz) -> 403", r.status_code == 403, f"-> {r.status_code}")

r = tu.get(BASE + "/taqsimot/excel", timeout=10)
check("GET /taqsimot/excel (huquqsiz) -> 403", r.status_code == 403, f"-> {r.status_code}")

r = tu.get(BASE + "/admin", timeout=10)
check("GET /admin (user rol) -> 403", r.status_code == 403, f"-> {r.status_code}")

r = tu.get(BASE + "/dashboard", timeout=10)
check("GET /dashboard (huquqsiz) -> 403", r.status_code == 403, f"-> {r.status_code}")


# ---------- 6. Admin huquq beradi: xodimlar view+add ----------
r = admin.post(
    BASE + "/admin/permissions/save",
    data={"user_id": testuser_id, "perm_xodimlar_view": "on", "perm_xodimlar_add": "on"},
    timeout=10,
    allow_redirects=False,
)
check(
    "POST /admin/permissions/save (xodimlar view+add)",
    r.status_code == 302 and "kind=error" not in r.headers.get("Location", ""),
    f"-> {r.headers.get('Location')}",
)

# ---------- 7. Endi testuser xodimlar ko'ra va qo'sha oladi ----------
r = tu.get(BASE + "/xodimlar", timeout=10)
check("GET /xodimlar (view berilgan) -> 200", r.status_code == 200, f"-> {r.status_code}")

r = tu.post(
    BASE + "/xodimlar/create",
    data={"tabel_raqami": "9999", "ism_familiyasi": "RBAC Test Xodim", "bo_lim_kodi": "RB", "bo_lim_nomi": "RBAC Bo'limi"},
    timeout=10,
    allow_redirects=False,
)
check(
    "POST /xodimlar/create (testuser, add berilgan)",
    r.status_code == 302 and "kind=error" not in r.headers.get("Location", ""),
    f"-> {r.headers.get('Location')}",
)

# edit huquqi yo'q -> 403
r = tu.post(
    BASE + "/xodimlar/1/update",
    data={"tabel_raqami": "1001", "ism_familiyasi": "Test Xodim", "bo_lim_kodi": "IT-01", "bo_lim_nomi": "IT Bo'limi"},
    timeout=10,
    allow_redirects=False,
)
check("POST /xodimlar/1/update (edit yo'q) -> 403", r.status_code == 403, f"-> {r.status_code}")

# delete huquqi yo'q -> 403
r = tu.post(BASE + "/xodimlar/9999/delete", timeout=10, allow_redirects=False)
check("POST /xodimlar/9999/delete (delete yo'q) -> 403", r.status_code == 403, f"-> {r.status_code}")

# ---------- 8. Admin edit+delete ham beradi ----------
r = admin.post(
    BASE + "/admin/permissions/save",
    data={
        "user_id": testuser_id,
        "perm_xodimlar_view": "on",
        "perm_xodimlar_add": "on",
        "perm_xodimlar_edit": "on",
        "perm_xodimlar_delete": "on",
    },
    timeout=10,
    allow_redirects=False,
)
check("POST /admin/permissions/save (xodimlar to'liq)", r.status_code == 302, f"-> {r.status_code}")

# Yangi qo'shilgan xodimning ID sini topamiz (tabel 9999) — tabel filtri (f0) bilan
r = tu.get(BASE + "/xodimlar", params={"f0": "9999"}, timeout=10)
m = re.search(r'data-id="(\d+)"\s*data-tabel="9999"', r.text)
new_xodim_id = m.group(1) if m else None
check("Yangi xodim ID topildi", bool(new_xodim_id), f"-> id={new_xodim_id}")

r = tu.post(
    BASE + f"/xodimlar/{new_xodim_id}/update",
    data={"tabel_raqami": "9998", "ism_familiyasi": "RBAC Test Xodim 2", "bo_lim_kodi": "RB", "bo_lim_nomi": "RBAC Bo'limi"},
    timeout=10,
    allow_redirects=False,
)
check(
    "POST /xodimlar/update (edit berilgan)",
    r.status_code == 302 and "kind=error" not in r.headers.get("Location", ""),
    f"-> {r.headers.get('Location')}",
)

r = tu.post(BASE + f"/xodimlar/{new_xodim_id}/delete", timeout=10, allow_redirects=False)
check(
    "POST /xodimlar/delete (delete berilgan)",
    r.status_code == 302 and "kind=error" not in r.headers.get("Location", ""),
    f"-> {r.headers.get('Location')}",
)

# ---------- 9. Taqsimot: faqat view ----------
r = admin.post(
    BASE + "/admin/permissions/save",
    data={
        "user_id": testuser_id,
        "perm_xodimlar_view": "on",
        "perm_xodimlar_add": "on",
        "perm_xodimlar_edit": "on",
        "perm_xodimlar_delete": "on",
        "perm_taqsimot_view": "on",
    },
    timeout=10,
    allow_redirects=False,
)
check("POST save (taqsimot view)", r.status_code == 302, f"-> {r.status_code}")

r = tu.get(BASE + "/taqsimot", timeout=10)
check("GET /taqsimot (view berilgan) -> 200", r.status_code == 200, f"-> {r.status_code}")
check("Status sahifasida 'Berish' tugmasi yo'q (tarixga ko'chdi)", 'onclick="openBerish(' not in r.text)

r = tu.post(
    BASE + "/taqsimot/berish",
    data={"xodim_id": 1, "qurilma_id": 1, "vaqt": "2026-01-15"},
    timeout=10,
    allow_redirects=False,
)

# ---------- 10. Parol reset ----------
r = admin.post(
    BASE + f"/admin/users/{testuser_id}/reset_password",
    data={"password": "newpass1"},
    timeout=10,
    allow_redirects=False,
)
check(
    "POST reset_password",
    r.status_code == 302 and "kind=error" not in r.headers.get("Location", ""),
    f"-> {r.headers.get('Location')}",
)

tu2, ok = login("testuser", "newpass1")
check("Yangi parol bilan login", ok)

_, bad = login("testuser", "test1234")
check("Eski parol ishlamasligi kerak", not bad)

# ---------- 11. Foydalanuvchini o'chirish ----------
r = admin.post(BASE + f"/admin/users/{testuser_id}/delete", timeout=10, allow_redirects=False)
check(
    "POST /admin/users/{id}/delete",
    r.status_code == 302 and "kind=error" not in r.headers.get("Location", ""),
    f"-> {r.headers.get('Location')}",
)

_, gone = login("testuser", "newpass1")
check("O'chirilgan user login qila olmaydi", not gone)

# ---------- 12. Admin regression: barcha sahifalar ----------
for path in ["/dashboard", "/xodimlar", "/qurilmalar", "/taqsimot", "/taqsimot/tarix", "/admin"]:
    r = admin.get(BASE + path, timeout=10)
    check(f"Admin GET {path}", r.status_code == 200, f"-> {r.status_code}")

# ---------- 13. Admin o'zini o'chira olmaydi (admin id=1) ----------
r = admin.post(BASE + "/admin/users/1/delete", timeout=10, allow_redirects=False)
loc = r.headers.get("Location", "")
check("Admin o'zini o'chira olmaydi (id=1)", r.status_code == 302 and "kind=error" in loc, f"-> {loc}")

# ---------- 14. Permissions sahifasi ochiladi ----------
r = admin.get(BASE + "/admin/permissions?user_id=1", timeout=10)
check("GET /admin/permissions (admin uchun)", r.status_code == 200, f"-> {r.status_code}")
check("Admin uchun 'to'liq huquqlar' izohi bor", "doimiy ochiq" in r.text)

# ---------- Natija ----------
passed = sum(1 for x in results if x.startswith("[PASS]"))
total = len(results)
print(f"\n{'=' * 50}\nNatija: {passed}/{total} test o'tdi")
if passed != total:
    print("Muvaffaqiyatsiz testlar:")
    for x in results:
        if x.startswith("[FAIL]"):
            print("  " + x)

import sys  # noqa: E402 — CI uchun: xato bo'lsa nol bo'lmagan chiqish kodi
sys.exit(0 if passed == total else 1)