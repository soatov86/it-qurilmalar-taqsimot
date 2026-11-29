"""AD/LDAP orqali kirish — integratsiya testlari (ishlab turgan server orqali).

1-qism doim bajariladi (LDAP server shart emas): sozlamalar, server javob bermasa
xatti-harakat, admin panel (AD foydalanuvchisi, parol tiklash taqiqlanishi).
2-qism LDAP_URL berilganda bajariladi (masalan, CI'dagi OpenLDAP konteyneri):
  LDAP_URL=ldap://127.0.0.1:389  LDAP_BASE=dc=example,dc=org
  LDAP_ADMIN_DN=cn=admin,dc=example,dc=org  LDAP_ADMIN_PW=admin
Diqqat: haqiqiy bazada emas, nusxa yoki bo'sh bazada ishga tushiring.
"""
import os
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


def login(login_, password):
    s = requests.Session()
    r = s.post(BASE + "/login", data={"login": login_, "password": password}, allow_redirects=False)
    if r.status_code != 302:
        # Muvaffaqiyatli kirish urinishlar hisoblagichini tozalaydi (login cheklovi 15 daqiqada 5 ta)
        requests.post(BASE + "/login", data={"login": "admin", "password": "admin"}, allow_redirects=False)
    return s, r


run = int(time.time()) % 100000
admin, r = login("admin", "admin")
check("Admin login", r.status_code == 302)
old = dict(testdb.connect().execute("SELECT kalit, qiymat FROM sozlamalar WHERE kalit LIKE 'ldap_%'").fetchall())

LDAP_OFF = {"ldap_rejim": "ad", "ldap_server": "", "ldap_domen": "", "action": "save"}

# ===================== 1. Server shart emas =====================
r = admin.post(BASE + "/admin/sozlamalar/ldap", data={"ldap_yoqilgan": "1", "ldap_rejim": "ad", "ldap_server": "",
               "action": "save"}, allow_redirects=False)
check("1a. Yoqilgan, lekin server yo'q -> xato", "kind=error" in loc(r), loc(r))
r = admin.post(BASE + "/admin/sozlamalar/ldap", data={"ldap_rejim": "ad", "ldap_server": "ldap://x", "ldap_filtr": "(cn=x)",
               "action": "save"}, allow_redirects=False)
check("1b. Filtrda {login} yo'q -> xato", "kind=error" in loc(r), loc(r))

# Javob bermaydigan server (1-port)
DOWN = {"ldap_yoqilgan": "1", "ldap_rejim": "ad", "ldap_server": "ldap://127.0.0.1:1", "ldap_domen": "example.local",
        "ldap_avto": "1", "ldap_bind_parol": "maxfiy-parol", "action": "save"}
r = admin.post(BASE + "/admin/sozlamalar/ldap", data=DOWN, allow_redirects=False)
check("1c. Sozlamalar saqlandi", "kind=error" not in loc(r) and one("SELECT qiymat FROM sozlamalar WHERE kalit='ldap_yoqilgan'")[0] == "1", loc(r))
page = admin.get(BASE + "/admin/sozlamalar").text
check("1d. Xizmat hisobi paroli sahifada ko'rsatilmaydi", "maxfiy-parol" not in page and "ldap_bind_parol" in page)
r = admin.post(BASE + "/admin/sozlamalar/ldap", data=dict(DOWN, ldap_bind_parol=""), allow_redirects=False)
check("1e. Bo'sh parol maydoni eski parolni o'chirmaydi", one("SELECT qiymat FROM sozlamalar WHERE kalit='ldap_bind_parol'")[0] == "maxfiy-parol")
r = admin.post(BASE + "/admin/sozlamalar/ldap", data=dict(DOWN, action="test"), allow_redirects=False)
check("1f. Tekshirish: ulanib bo'lmadi xabari", "kind=error" in loc(r) and "ulanib" in loc(r).lower(), loc(r)[:120])

_, r = login(f"aduser{run}", "Parol123")
check("1g. Domen serveri javob bermasa -> 503 va tushunarli xabar", r.status_code == 503 and "Domen serveriga" in r.text, str(r.status_code))
check("1h. ... va foydalanuvchi yaratilmaydi", one("SELECT 1 FROM users WHERE login=?", f"aduser{run}") is None)
_, r = login("admin", "admin")
check("1i. Mahalliy admin LDAP ishlamasa ham kiradi", r.status_code == 302)
_, r = login("admin", "xato")
check("1j. Mahalliy foydalanuvchi uchun LDAP so'ralmaydi (401, 503 emas)", r.status_code == 401)

# Admin AD foydalanuvchisini qo'lda qo'shadi (parolsiz)
LU = f"adm{run}"
r = admin.post(BASE + "/admin/users/create", data={"login": LU, "auth_source": "ldap", "full_name": "AD Qo'lda"},
               allow_redirects=False)
row = one("SELECT auth_source, password_hash FROM users WHERE login=?", LU)
check("1k. AD foydalanuvchisi parolsiz yaratildi", row is not None and row[0] == "ldap" and row[1] == "!ldap", str(row))
uid = one("SELECT id FROM users WHERE login=?", LU)[0] if row else 0
_, r = login(LU, "!ldap")
check("1l. '!ldap' bilan mahalliy kirib bo'lmaydi", r.status_code in (401, 503))
r = admin.post(BASE + f"/admin/users/{uid}/reset_password", data={"password": "yangi123"}, allow_redirects=False)
check("1m. AD foydalanuvchisiga parol o'rnatib bo'lmaydi", "kind=error" in loc(r), loc(r))
r = admin.get(BASE + "/admin")
check("1n. Admin panelda AD belgisi", f"<strong>{LU}</strong> <span class=\"badge badge-user\"" in r.text)
r = admin.post(BASE + "/admin/users/create", data={"login": f"loc{run}", "auth_source": "local", "password": ""},
               allow_redirects=False)
check("1o. Mahalliy foydalanuvchi parolsiz yaratilmaydi", "kind=error" in loc(r))
admin_id = one("SELECT id FROM users WHERE login='admin'")[0]
r = admin.post(BASE + f"/admin/users/{admin_id}/update", data={"login": "admin", "role": "admin", "auth_source": "ldap"},
               allow_redirects=False)
check("1p. Admin o'z kirish manbasini o'zgartira olmaydi", "kind=error" in loc(r) and one("SELECT auth_source FROM users WHERE id=?", admin_id)[0] == "local")
r = admin.post(BASE + f"/admin/users/{uid}/update", data={"login": LU, "role": "user", "auth_source": "local"}, allow_redirects=False)
check("1q. AD -> mahalliy: parol o'rnatish so'raladi", "parol" in loc(r).lower() and one("SELECT auth_source FROM users WHERE id=?", uid)[0] == "local", loc(r))
admin.post(BASE + f"/admin/users/{uid}/delete", allow_redirects=False)

# ===================== 2. Haqiqiy LDAP server (OpenLDAP) =====================
LDAP_URL = os.environ.get("LDAP_URL")
if LDAP_URL:
    from ldap3 import ALL_ATTRIBUTES, MODIFY_ADD, Connection, Server  # noqa: F401

    base = os.environ.get("LDAP_BASE", "dc=example,dc=org")
    adn, apw = os.environ.get("LDAP_ADMIN_DN", f"cn=admin,{base}"), os.environ.get("LDAP_ADMIN_PW", "admin")
    c = Connection(Server(LDAP_URL), adn, apw, auto_bind=True)
    c.add(f"ou=people{run},{base}", "organizationalUnit")
    pe = f"ou=people{run},{base}"
    alice, bob = f"alice{run}", f"bob{run}"
    for u, pw, cn in ((alice, "AlicePw1", "Alice Karimova"), (bob, "BobPw1", "Bob Toshev")):
        c.add(f"uid={u},{pe}", ["inetOrgPerson"], {"cn": cn, "sn": cn.split()[-1], "userPassword": pw,
                                                    "telephoneNumber": "+998 71 200 00 00"})
    grp = f"cn=itq{run},{pe}"
    c.add(grp, "groupOfNames", {"member": [f"uid={alice},{pe}"]})
    check("2a. OpenLDAP'da test foydalanuvchilari yaratildi", c.result["description"] == "success", str(c.result))

    CFG = {"ldap_yoqilgan": "1", "ldap_rejim": "ldap", "ldap_server": LDAP_URL, "ldap_base_dn": base,
           "ldap_bind_dn": adn, "ldap_bind_parol": apw, "ldap_guruh": grp, "ldap_avto": "1", "action": "save"}
    r = admin.post(BASE + "/admin/sozlamalar/ldap", data=dict(CFG, action="test"), allow_redirects=False)
    check("2b. Tekshirish: serverga ulanish", "kind=error" not in loc(r), loc(r))
    r = admin.post(BASE + "/admin/sozlamalar/ldap", data=dict(CFG, action="test", test_login=alice, test_parol="AlicePw1"),
                   allow_redirects=False)
    check("2c. Tekshirish: foydalanuvchi bilan to'liq kirish", "kind=error" not in loc(r) and alice in loc(r), loc(r))
    r = admin.post(BASE + "/admin/sozlamalar/ldap", data=CFG, allow_redirects=False)
    check("2d. Sozlamalar saqlandi", "kind=error" not in loc(r), loc(r))

    s, r = login(alice.upper(), "AlicePw1")
    row = one("SELECT auth_source, full_name, role, telefon FROM users WHERE login=?", alice)
    check("2e. Guruh a'zosi kiradi va avtomatik yaratiladi", r.status_code == 302 and row is not None
          and row[0] == "ldap" and row[1] == "Alice Karimova" and row[2] == "user", f"{r.status_code} {row}")
    check("2f. Telefon LDAP'dan olindi", row and row[3] == "+998 71 200 00 00")
    check("2g. Yangi foydalanuvchida huquq yo'q", one("SELECT COUNT(*) FROM permissions p JOIN users u ON u.id=p.user_id "
          "WHERE u.login=? AND (p.can_view OR p.can_add OR p.can_edit OR p.can_delete)", alice)[0] == 0)
    _, r = login(alice, "noto'g'ri")
    check("2h. Noto'g'ri parol -> 401", r.status_code == 401)
    _, r = login(alice, "")
    check("2i. Bo'sh parol -> rad etiladi", r.status_code in (401, 422))
    _, r = login(bob, "BobPw1")
    check("2j. Guruhga a'zo bo'lmagan -> 401, yaratilmaydi", r.status_code == 401 and one("SELECT 1 FROM users WHERE login=?", bob) is None)
    _, r = login(f"*)(uid={alice}", "AlicePw1")
    check("2k. LDAP injection urinishi -> 401", r.status_code == 401)
    _, r = login(alice, "AlicePw1")
    check("2l. Ikkinchi kirish — yangi foydalanuvchi yaratilmaydi", r.status_code == 302
          and one("SELECT COUNT(*) FROM users WHERE login=?", alice)[0] == 1)
    aid = one("SELECT id FROM users WHERE login=?", alice)[0]
    admin.post(BASE + f"/admin/users/{aid}/toggle_active", allow_redirects=False)
    _, r = login(alice, "AlicePw1")
    check("2m. Bloklangan AD foydalanuvchisi kira olmaydi", r.status_code == 403)
    admin.post(BASE + f"/admin/users/{aid}/toggle_active", allow_redirects=False)

    r = admin.post(BASE + "/admin/sozlamalar/ldap", data=dict(CFG, ldap_guruh="", ldap_avto=""), allow_redirects=False)
    _, r = login(bob, "BobPw1")
    check("2n. Avtomatik yaratish o'chiq -> yangi foydalanuvchi kira olmaydi", r.status_code == 401)
    r = admin.post(BASE + "/admin/sozlamalar/ldap", data=dict(CFG, ldap_yoqilgan=""), allow_redirects=False)
    _, r = login(alice, "AlicePw1")
    check("2o. LDAP o'chirilsa AD foydalanuvchisi kira olmaydi", r.status_code == 401)

    admin.post(BASE + f"/admin/users/{aid}/delete", allow_redirects=False)
    for dn in (grp, f"uid={alice},{pe}", f"uid={bob},{pe}", pe):
        c.delete(dn)
    c.unbind()
else:
    print("(LDAP_URL berilmagan — haqiqiy LDAP server testlari o'tkazib yuborildi)")

# ===================== Tozalash =====================
con = testdb.connect()
con.execute("DELETE FROM sozlamalar WHERE kalit LIKE 'ldap_%'")
for k, v in old.items():
    con.execute("INSERT INTO sozlamalar (kalit, qiymat) VALUES (?, ?)", (k, v))
con.commit()
con.close()
check("Tozalash", one("SELECT 1 FROM users WHERE login=?", LU) is None)

passed = sum(results)
print(f"\n{passed}/{len(results)} passed")
sys.exit(0 if passed == len(results) else 1)
