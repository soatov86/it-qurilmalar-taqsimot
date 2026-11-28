"""10 ta qurilma va 10 ta foydalanuvchi qo'shadi."""
import requests

BASE = "http://127.0.0.1:8000"

s = requests.Session()
r = s.post(BASE + "/login", data={"login": "admin", "password": "admin"}, allow_redirects=False)
assert "dashboard" in r.headers.get("Location", ""), "Admin login muvaffaqiyatsiz"
print("Admin login OK")

# ---------- 10 ta qurilma ----------
qurilmalar = [
    ("Notebook", "Lenovo ThinkPad X1 Carbon", "SN-LNV-88231", "403001"),
    ("Notebook", "HP EliteBook 840 G8", "SN-HP-77120", "403002"),
    ("Notebook", "Dell Latitude 7420", "SN-DEL-55901", "403003"),
    ("PC", "HP ProDesk 400 G9", "SN-HP-33450", "403004"),
    ("PC", "Dell OptiPlex 7090", "SN-DEL-90112", "403005"),
    ("Printer", "HP LaserJet Pro M404dn", "SN-HP-22019", "403006"),
    ("Printer", "Epson L3250", "SN-EP-44871", "403007"),
    ("Projector", "Epson EB-X51", "SN-EP-11230", "403008"),
    ("Skaner", "Canon LiDE 120", "SN-CN-66742", "403009"),
    ("Notebook", "ASUS ROG Zephyrus G14", "SN-AS-30988", "403010"),
]

q_ok = 0
for turi, modeli, seria, inventar in qurilmalar:
    r = s.post(
        BASE + "/qurilmalar/create",
        data={"turi": turi, "modeli": modeli, "seria_raqami": seria, "inventar_raqami": inventar},
        timeout=10,
        allow_redirects=False,
    )
    loc = r.headers.get("Location", "")
    if r.status_code == 302 and "kind=error" not in loc:
        q_ok += 1
        print(f"[OK] {inventar} - {turi} {modeli}")
    else:
        print(f"[XATO] {inventar}: {loc}")
print(f"Qurilmalar: {q_ok}/10 qo'shildi")

# ---------- 10 ta foydalanuvchi ----------
users = [
    ("karimov", "karimov123", "Karimov Aziz"),
    ("jasur", "jasur123", "Toshpo'latov Jasur"),
    ("malika", "malika123", "Qodirova Malika"),
    ("dilshod", "dilshod123", "Rahimov Dilshod"),
    ("zarina", "zarina123", "Yusupova Zarina"),
    ("bekzod", "bekzod123", "Ergashev Bekzod"),
    ("gulnora", "gulnora123", "Sattorova Gulnora"),
    ("shohruh", "shohruh123", "Nazarov Shohruh"),
    ("kamola", "kamola123", "Abdullayeva Kamola"),
    ("javlon", "javlon123", "Ruzimuratov Javlon"),
]

u_ok = 0
for login, parol, ism in users:
    r = s.post(
        BASE + "/admin/users/create",
        data={"login": login, "password": parol, "full_name": ism, "role": "user"},
        timeout=10,
        allow_redirects=False,
    )
    loc = r.headers.get("Location", "")
    if r.status_code == 302 and "kind=error" not in loc:
        u_ok += 1
        print(f"[OK] {login} ({ism})")
    else:
        print(f"[XATO] {login}: {loc}")
print(f"Foydalanuvchilar: {u_ok}/10 qo'shildi")
