"""Sahifalar bo'yicha alohida huquqlar test (dashboard + tarix yangi ruhsatlar)."""
import re

import requests

import csrf_helper  # noqa: F401 — POST so'rovlarga CSRF tokeni (brauzerdagi kabi)

BASE = "http://127.0.0.1:8000"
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


# ---------- Admin ----------
admin = requests.Session()
r = admin.post(BASE + "/login", data={"login": "admin", "password": "admin"}, allow_redirects=False)
check("Admin login", r.status_code == 302, f"-> {r.headers.get('Location')}")

# ---------- Test user yaratish ----------
LOGIN = "permtest1"
r = admin.post(BASE + "/admin/users/create",
               data={"login": LOGIN, "password": "test1234", "full_name": "Perm Test", "role": "user"},
               timeout=10, allow_redirects=False)
check("Test user yaratildi", r.status_code == 302 and "kind=error" not in r.headers.get("Location", ""),
      r.headers.get("Location", ""))

r = admin.get(BASE + "/admin/permissions", timeout=10)
m = re.search(r'<option value="(\d+)"[^>]*>\s*' + LOGIN, r.text)
uid = m.group(1)
check("Test user ID topildi", bool(uid), f"-> id={uid}")

# ---------- A. 0 huquq ----------
s, r = login_session(LOGIN, "test1234")
check("A: login -> /dashboard (hech qanday huquq yo'q)", r.status_code == 302 and r.headers.get("Location", "").endswith("/dashboard"),
      f"-> {r.headers.get('Location')}")
for path in ("/dashboard", "/xodimlar", "/qurilmalar", "/taqsimot", "/taqsimot/tarix"):
    rr = s.get(BASE + path, timeout=10)
    check(f"A: {path} -> 403", rr.status_code == 403, f"-> {rr.status_code}")

# ---------- B. dashboard.view ----------
r = save_perms(uid, dashboard_view=True)
check("B: dashboard.view berildi", r.status_code == 302 and "kind=error" not in r.headers.get("Location", ""), "")
s, r = login_session(LOGIN, "test1234")
check("B: login -> /dashboard", r.headers.get("Location", "").endswith("/dashboard"), f"-> {r.headers.get('Location')}")
rr = s.get(BASE + "/dashboard", timeout=10)
check("B: /dashboard -> 200", rr.status_code == 200, f"-> {rr.status_code}")
check("B: navbar'da Bosh sahifa bor", ">Bosh sahifa<" in rr.text)
check("B: navbar'da Xodimlar yo'q", ">Xodimlar<" not in rr.text)
check("B: navbar'da Qurilmalar tarixi yo'q", ">Qurilmalar tarixi<" not in rr.text)
rr = s.get(BASE + "/xodimlar", timeout=10)
check("B: /xodimlar -> 403", rr.status_code == 403, f"-> {rr.status_code}")

# ---------- C. faqat taqsimot.view (tarix YO'Q) ----------
r = save_perms(uid, taqsimot_view=True)
check("C: taqsimot.view berildi", r.status_code == 302, "")
s, r = login_session(LOGIN, "test1234")
check("C: login -> /taqsimot (birinchi ruxsatli sahifa)", r.headers.get("Location", "").endswith("/taqsimot"),
      f"-> {r.headers.get('Location')}")
rr = s.get(BASE + "/taqsimot", timeout=10)
check("C: /taqsimot -> 200", rr.status_code == 200, f"-> {rr.status_code}")
rr = s.get(BASE + "/taqsimot/tarix", timeout=10)
check("C: /taqsimot/tarix -> 403 (tarix alohida!)", rr.status_code == 403, f"-> {rr.status_code}")
check("C: navbar'da Qurilmalar statusi bor", ">Qurilmalar statusi<" in s.get(BASE + "/taqsimot", timeout=10).text)
check("C: navbar'da Qurilmalar tarixi yo'q", ">Qurilmalar tarixi<" not in s.get(BASE + "/taqsimot", timeout=10).text)
check("C: navbar'da Bosh sahifa yo'q", ">Bosh sahifa<" not in s.get(BASE + "/taqsimot", timeout=10).text)

# ---------- D. + tarix.view ----------
r = save_perms(uid, taqsimot_view=True, tarix_view=True)
check("D: tarix.view berildi", r.status_code == 302, "")
s, r = login_session(LOGIN, "test1234")
rr = s.get(BASE + "/taqsimot/tarix", timeout=10)
check("D: /taqsimot/tarix -> 200", rr.status_code == 200, f"-> {rr.status_code}")
check("D: navbar'da Qurilmalar tarixi bor", ">Qurilmalar tarixi<" in rr.text)
check("D: Excel tugmasi bor", "tarix/excel" in rr.text)
rr = s.get(BASE + "/taqsimot/tarix/excel", timeout=10)
check("D: /taqsimot/tarix/excel -> 200", rr.status_code == 200, f"-> {rr.status_code}")
rr = s.get(BASE + "/dashboard", timeout=10)
check("D: /dashboard -> 403 (dashboard huquqi o'chgan)", rr.status_code == 403, f"-> {rr.status_code}")

# ---------- E. Matritsada 5 sahifa ----------
r = admin.get(BASE + f"/admin/permissions?user_id={uid}", timeout=10)
for label in ("Bosh sahifa", "Xodimlar", "Qurilmalar", "Qurilmalar statusi", "Qurilmalar tarixi"):
    check(f"E: matritsada '{label}' bor", f"><strong>{label}</strong>" in r.text)
check("E: dashboard faqat view checkbox", 'name="perm_dashboard_view"' in r.text and 'name="perm_dashboard_add"' not in r.text)
check("E: taqsimot faqat view checkbox", 'name="perm_taqsimot_view"' in r.text and 'name="perm_taqsimot_add"' not in r.text)
check("E: tarix 4 checkbox (view/add/edit/delete)", all(f'name="perm_tarix_{a}"' in r.text for a in ("view", "add", "edit", "delete")))
check("E: tarix view tanlangan", re.search(r'name="perm_tarix_view" class="perm-check"\s*checked', r.text) is not None)

# ---------- F. Admin uchun hamma narsa ishlaydi ----------
for path in ("/dashboard", "/xodimlar", "/qurilmalar", "/taqsimot", "/taqsimot/tarix"):
    rr = admin.get(BASE + path, timeout=10)
    check(f"F: admin {path} -> 200", rr.status_code == 200, f"-> {rr.status_code}")

# ---------- Tozalash: test user o'chirish ----------
r = admin.post(BASE + f"/admin/users/{uid}/delete", timeout=10, allow_redirects=False)
check("Tozalish: test user o'chirildi", r.status_code == 302 and "kind=error" not in r.headers.get("Location", ""), "")

print()
if failures:
    print(f"MAG'LUB: {len(failures)} ta test: {failures}")
else:
    print("BARCHA TESTLAR O'TDI")

import sys  # noqa: E402 — CI uchun: xato bo'lsa nol bo'lmagan chiqish kodi
sys.exit(1 if failures else 0)
