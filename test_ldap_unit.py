"""AD/LDAP autentifikatsiya mantiqi — unit testlar (server kerak emas).

ldap3 ulanishi soxta (fake) obyekt bilan almashtiriladi: qaysi hisob bilan bog'lanilgani,
qanday filtr bilan qidirilgani va guruh tekshiruvi to'g'ri ishlashi tekshiriladi.
"""
import sys

from app import ldap_auth

results = []


def check(name, ok, detail=""):
    results.append(ok)
    print(("PASS" if ok else "FAIL"), "-", name, detail)


class FakeConn:
    """Soddalashtirilgan katalog: {bind_user: parol}, foydalanuvchilar va guruh a'zolari."""
    log = []

    def __init__(self, directory, user, password):
        self.d, self.user, self.password = directory, user, password
        self.result, self.response = {"description": "success"}, []

    def bind(self):
        FakeConn.log.append(("bind", self.user))
        ok = self.user is None or self.d["binds"].get(self.user) == self.password
        self.result = {"description": "success" if ok else "invalidCredentials"}
        return ok

    def search(self, base, flt, search_scope=None, attributes=None, size_limit=0):
        FakeConn.log.append(("search", base, flt))
        self.response = []
        if "memberOf:1.2.840.113556.1.4.1941:=" in flt or "member=" in flt:
            for dn in self.d["group_members"]:
                if dn.replace("=", "\\3d") in flt or dn in flt:
                    self.response = [{"type": "searchResEntry", "dn": dn, "attributes": {}}]
            return bool(self.response)
        for login, entry in self.d["users"].items():
            if f"={login})" in flt:
                self.response = [{"type": "searchResEntry", "dn": entry["dn"], "attributes": entry["attrs"]}]
        return bool(self.response)

    def unbind(self):
        pass


DIR = {
    "binds": {"ivanov@example.local": "P@ss1", "EXAMPLE\\petrov": "P@ss2", "cn=reader,dc=ex,dc=org": "rpw",
              "uid=alice,ou=people,dc=ex,dc=org": "apw"},
    "users": {
        "ivanov": {"dn": "CN=Ivanov Ivan,OU=Users,DC=example,DC=local",
                   "attrs": {"displayName": ["Ivanov Ivan"], "telephoneNumber": ["+998 90 000 00 01"]}},
        "petrov": {"dn": "CN=Petrov,OU=Users,DC=example,DC=local", "attrs": {"cn": ["Petrov"]}},
        "alice": {"dn": "uid=alice,ou=people,dc=ex,dc=org", "attrs": {"cn": ["Alice A"]}},
    },
    "group_members": [],
}

ldap_auth._servers = lambda cfg: object()
ldap_auth._connection = lambda cfg, server, user=None, password=None: FakeConn(DIR, user, password)

AD = {"ldap_yoqilgan": "1", "ldap_rejim": "ad", "ldap_server": "ldaps://dc1.example.local", "ldap_domen": "example.local"}

# --- yordamchi funksiyalar
check("normalize: DOMEN\\login", ldap_auth.normalize_login("EXAMPLE\\Ivanov") == "ivanov")
check("normalize: login@domen", ldap_auth.normalize_login(" Ivanov@example.local ") == "ivanov")
check("domen -> DN", ldap_auth._domain_to_dn("example.local") == "DC=example,DC=local")
check("enabled: server bo'sh bo'lsa o'chiq", not ldap_auth.enabled({"ldap_yoqilgan": "1", "ldap_server": ""}))

# --- AD rejimi
FakeConn.log = []
r = ldap_auth.authenticate(AD, "Ivanov", "P@ss1")
check("AD: to'g'ri parol -> kiradi", r is not None and r["login"] == "ivanov" and r["full_name"] == "Ivanov Ivan", str(r))
check("AD: UPN bilan bog'lanildi", ("bind", "ivanov@example.local") in FakeConn.log)
check("AD: base DN domendan olindi", any(x[0] == "search" and x[1] == "DC=example,DC=local" for x in FakeConn.log))
check("AD: telefon olindi", r and r["telefon"] == "+998 90 000 00 01")
check("AD: noto'g'ri parol -> None", ldap_auth.authenticate(AD, "ivanov", "xato") is None)
FakeConn.log = []
check("AD: bo'sh parol -> None (bog'lanishga urinmaydi)", ldap_auth.authenticate(AD, "ivanov", "") is None and not FakeConn.log)
check("AD: NetBIOS domen -> DOMEN\\login", ldap_auth.authenticate(dict(AD, ldap_domen="EXAMPLE", ldap_base_dn="DC=example,DC=local"),
                                                              "petrov", "P@ss2") is not None)
FakeConn.log = []
DIR["binds"]["ivanov*)(objectclass=*@example.local"] = "P@ss1"  # bog'lanish o'tsin — qidiruv filtri tekshiriladi
r = ldap_auth.authenticate(AD, "ivanov*)(objectClass=*", "P@ss1")
flts = [x[2] for x in FakeConn.log if x[0] == "search"]
check("AD: filtr belgilari ekranlanadi (LDAP injection)",
      flts and all("*)(" not in f and "\\2a\\29\\28" in f for f in flts) and r is None, str(flts))

# guruh
AD_G = dict(AD, ldap_guruh="CN=ITQ,OU=Groups,DC=example,DC=local")
DIR["group_members"] = []
check("AD guruh: a'zo emas -> None", ldap_auth.authenticate(AD_G, "ivanov", "P@ss1") is None)
DIR["group_members"] = ["CN=Ivanov Ivan,OU=Users,DC=example,DC=local"]
check("AD guruh: a'zo -> kiradi", ldap_auth.authenticate(AD_G, "ivanov", "P@ss1") is not None)
gf = [x[2] for x in FakeConn.log if x[0] == "search" and "1.2.840.113556.1.4.1941" in x[2]]
check("AD guruh: ichma-ich guruh qoidasi ishlatildi", bool(gf), str(gf[-1:]))

# sozlama xatolari
try:
    ldap_auth.authenticate(dict(AD, ldap_domen=""), "ivanov", "P@ss1")
    check("AD: domen yo'q -> LdapError", False)
except ldap_auth.LdapError as e:
    check("AD: domen yo'q -> LdapError", e.key == "AD domeni kiritilmagan")
try:
    ldap_auth.authenticate(dict(AD, ldap_filtr="(cn=x)"), "ivanov", "P@ss1")
    check("Filtrda {login} yo'q -> LdapError", False)
except ldap_auth.LdapError:
    check("Filtrda {login} yo'q -> LdapError", True)

# --- Oddiy LDAP rejimi (qidirish + foydalanuvchi DN bilan bog'lanish)
LD = {"ldap_yoqilgan": "1", "ldap_rejim": "ldap", "ldap_server": "ldap://x", "ldap_base_dn": "dc=ex,dc=org",
      "ldap_bind_dn": "cn=reader,dc=ex,dc=org", "ldap_bind_parol": "rpw"}
FakeConn.log = []
r = ldap_auth.authenticate(LD, "alice", "apw")
check("LDAP: xizmat hisobi, so'ng foydalanuvchi DN bilan", r is not None and ("bind", "cn=reader,dc=ex,dc=org") in FakeConn.log
      and ("bind", "uid=alice,ou=people,dc=ex,dc=org") in FakeConn.log, str(FakeConn.log))
check("LDAP: uid filtri", any(x[0] == "search" and x[2] == "(uid=alice)" for x in FakeConn.log))
check("LDAP: noto'g'ri parol -> None", ldap_auth.authenticate(LD, "alice", "bad") is None)
check("LDAP: noma'lum foydalanuvchi -> None", ldap_auth.authenticate(LD, "nobody", "x") is None)
try:
    ldap_auth.authenticate(dict(LD, ldap_bind_parol="wrong"), "alice", "apw")
    check("LDAP: xizmat hisobi paroli xato -> LdapError", False)
except ldap_auth.LdapError:
    check("LDAP: xizmat hisobi paroli xato -> LdapError", True)

# --- server manzili tekshiruvi (haqiqiy _servers)
import importlib
real = importlib.reload(ldap_auth)
try:
    real._servers({"ldap_server": "http://dc1"})
    check("Server: http:// rad etiladi", False)
except real.LdapError:
    check("Server: http:// rad etiladi", True)
srv = real._servers({"ldap_server": "ldaps://dc1.example.local"})
check("Server: ldaps -> 636-port, SSL", srv.port == 636 and srv.ssl)
ok, key, args = real.test_connection({"ldap_rejim": "ad", "ldap_server": "ldap://127.0.0.1:1", "ldap_domen": "x.local"})
check("Ulanib bo'lmasa -> tushunarli xato", not ok and key.startswith("LDAP serverga ulanib bo'lmadi"), key)

passed = sum(results)
print(f"\n{passed}/{len(results)} passed")
sys.exit(0 if passed == len(results) else 1)
