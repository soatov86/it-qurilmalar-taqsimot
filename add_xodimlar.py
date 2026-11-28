"""50 ta xodim qo'shadi."""
import requests

BASE = "http://127.0.0.1:8000"

s = requests.Session()
r = s.post(BASE + "/login", data={"login": "admin", "password": "admin"}, allow_redirects=False)
assert "dashboard" in r.headers.get("Location", ""), "Admin login muvaffaqiyatsiz"
print("Admin login OK")

# (ism_familiyasi, bo_lim_kodi, bo_lim_nomi)
xodimlar = [
    # IT bo'limi (10)
    ("Aliyev Temur", "IT01", "IT bo'limi"),
    ("Islomova Nigora", "IT01", "IT bo'limi"),
    ("Abdullayev Sardor", "IT01", "IT bo'limi"),
    ("Mirzayeva Dilnoza", "IT01", "IT bo'limi"),
    ("Tursunov Otabek", "IT01", "IT bo'limi"),
    ("Raximova Sevinch", "IT01", "IT bo'limi"),
    ("Qosimov Farrux", "IT01", "IT bo'limi"),
    ("Saidova Laylo", "IT01", "IT bo'limi"),
    ("Yusupov Nodir", "IT01", "IT bo'limi"),
    ("Karimova Zilola", "IT01", "IT bo'limi"),
    # Moliya bo'limi (10)
    ("Nazarov Javohir", "FIN01", "Moliya bo'limi"),
    ("Sattorova Madina", "FIN01", "Moliya bo'limi"),
    ("Ergashev Ulug'bek", "FIN01", "Moliya bo'limi"),
    ("Abdurahimova Feruza", "FIN01", "Moliya bo'limi"),
    ("To'xtayev Shavkat", "FIN01", "Moliya bo'limi"),
    ("G'aniyeva Umida", "FIN01", "Moliya bo'limi"),
    ("Ruziyev Behruz", "FIN01", "Moliya bo'limi"),
    ("Xolmatova Shaxnoza", "FIN01", "Moliya bo'limi"),
    ("Ismoilov Doston", "FIN01", "Moliya bo'limi"),
    ("Yusupova Kamola", "FIN01", "Moliya bo'limi"),
    # HR bo'limi (8)
    ("Mirsaidov Azim", "HR01", "HR bo'limi"),
    ("Qudratova Nodira", "HR01", "HR bo'limi"),
    ("Sultonov Bekzod", "HR01", "HR bo'limi"),
    ("Rahimova Gulbahor", "HR01", "HR bo'limi"),
    ("Ashurov Sanjar", "HR01", "HR bo'limi"),
    ("Toshpulatova Zarina", "HR01", "HR bo'limi"),
    ("Hamidov Oydin", "HR01", "HR bo'limi"),
    ("Nazarova Mavluda", "HR01", "HR bo'limi"),
    # Marketing bo'limi (12)
    ("Ergashov Jasurbek", "MKT01", "Marketing bo'limi"),
    ("Karimova Shahzoda", "MKT01", "Marketing bo'limi"),
    ("Tojiboev Rustam", "MKT01", "Marketing bo'limi"),
    ("Islomova Nilufar", "MKT01", "Marketing bo'limi"),
    ("Abdullayev Shohruh", "MKT01", "Marketing bo'limi"),
    ("Mirzayeva Anora", "MKT01", "Marketing bo'limi"),
    ("Tursunova Gulnora", "MKT01", "Marketing bo'limi"),
    ("Raximov Azizbek", "MKT01", "Marketing bo'limi"),
    ("Qosimova Madaniya", "MKT01", "Marketing bo'limi"),
    ("Saidov Komil", "MKT01", "Marketing bo'limi"),
    ("Yusupova Dilfuza", "MKT01", "Marketing bo'limi"),
    ("Karimov Shohzod", "MKT01", "Marketing bo'limi"),
    # Sotuv bo'limi (10)
    ("Nazarova Dilorom", "SAL01", "Sotuv bo'limi"),
    ("Sattorov Bekzodbek", "SAL01", "Sotuv bo'limi"),
    ("Ergasheva Zuhra", "SAL01", "Sotuv bo'limi"),
    ("Abdurahimov Azimjon", "SAL01", "Sotuv bo'limi"),
    ("To'xtayeva Shohista", "SAL01", "Sotuv bo'limi"),
    ("G'aniyev Farruxbek", "SAL01", "Sotuv bo'limi"),
    ("Ruziyeva Nilufer", "SAL01", "Sotuv bo'limi"),
    ("Xolmatov Sardorbek", "SAL01", "Sotuv bo'limi"),
    ("Ismoilova Zuxra", "SAL01", "Sotuv bo'limi"),
    ("Mirsaidova Murodjon", "SAL01", "Sotuv bo'limi"),
]

ok, xato = 0, 0
for i, (ism, kod, nom) in enumerate(xodimlar, start=1):
    tabel = str(20000 + i)
    r = s.post(
        BASE + "/xodimlar/create",
        data={"tabel_raqami": tabel, "ism_familiyasi": ism, "bo_lim_kodi": kod, "bo_lim_nomi": nom},
        timeout=10,
        allow_redirects=False,
    )
    loc = r.headers.get("Location", "")
    if r.status_code == 302 and "kind=error" not in loc:
        ok += 1
    else:
        xato += 1
        print(f"[XATO] {tabel} {ism}: {loc}")

print(f"\nNatija: {ok}/50 xodim qo'shildi, xatolar: {xato}")
