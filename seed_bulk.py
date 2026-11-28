"""Bosh sahifani ko'p ma'lumot holatida ko'rish uchun test ma'lumotlari kiritish.

- 10 ta yangi bo'lim, 40 ta yangi xodim (har bo'limga 4 tadan)
- 84 ta yangi qurilma, 12 xil tur (7 tasi yangi: Tablet, Monitor, Ruter,
  Switch, Kamera, IP-telefon, UPS)
- 46 ta berilgan, 26 ta qaytarilgan, 12 ta hisobdan chiqarilgan
- Taqsimot yozuvlari ilovaning mantig'iga mos kiritiladi
"""
import os
import random
import sqlite3
from datetime import date, timedelta

DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "it_hisobot.db")
conn = sqlite3.connect(DB)
cur = conn.cursor()

# Idempotlik: allaqachon kiritilgan bo'lsa to'xtatamiz
cur.execute("SELECT COUNT(*) FROM qurilmalar WHERE inventar_raqami LIKE 'INV-6%'")
if cur.fetchone()[0] > 0:
    print("Ma'lumotlar allaqachon kiritilgan — to'xtataman.")
    conn.close()
    raise SystemExit

cur.execute("SELECT id FROM users WHERE login = 'admin'")
admin_id = cur.fetchone()[0]

start = date(2026, 1, 1)
end = date.today() - timedelta(days=1)
span = (end - start).days

def rand_date():
    return (start + timedelta(days=random.randint(0, span))).isoformat()

def rand_dt():
    d = start + timedelta(days=random.randint(0, span))
    return f"{d.isoformat()} {random.randint(0,23):02d}:{random.randint(0,59):02d}:{random.randint(0,59):02d}"

def rand_phone():
    return f"+998 9{random.randint(0,5)} {random.randint(100,999)} {random.randint(10,99)} {random.randint(10,99)}"

# ---------- 1. Bo'limlar va xodimlar ----------
BO_LIMLAR = [
    ("BUX", "Buxgalariya bo'limi"),
    ("HR", "HR bo'limi"),
    ("SOTUV", "Sotuv bo'limi"),
    ("MARK", "Marketing bo'limi"),
    ("XAVF", "Xavfsizlik bo'limi"),
    ("YUR", "Yuridik bo'limi"),
    ("ARXIV", "Arxiv bo'limi"),
    ("LOG", "Logistika bo'limi"),
    ("DAST", "Dasturiy ta'minot"),
    ("TARMOQ", "Tarmoq xizmati"),
]
FIRST_M = ["Bekzod", "Shohruh", "Temur", "Jasur", "Dilshod", "Farrux", "Aziz", "Rustam", "Otabek", "Sardor"]
FIRST_F = ["Nilufar", "Sevinch", "Zarina", "Guldana", "Laylo", "Madina", "Dilnoza", "Kamola", "Aziza", "Nigora"]
LAST_M = ["Aliyev", "Karimov", "Rahimov", "Yusupov", "Ergashev", "Nazarov", "Sattorov", "Mirzayev", "Abdullayev", "Toshev"]
LAST_F = ["Karimova", "Abdullayeva", "Toshpo'latova", "Islomova", "Olimova", "Qosimova", "Sobirova", "Rahimova", "Yusupova", "Nazarova"]

cur.execute("SELECT tabel_raqami FROM xodimlar")
existing_tables = {r[0] for r in cur.fetchall()}
table_no = 9001
while str(table_no) in existing_tables:
    table_no += 1

new_xodim_ids = []
for kod, nom in BO_LIMLAR:
    for i in range(4):
        j = i % 10
        if i % 2 == 0:
            name = f"{LAST_M[j]} {FIRST_M[j]}"
        else:
            name = f"{LAST_F[j]} {FIRST_F[j]}"
        phone = rand_phone() if random.random() < 0.6 else None
        created = rand_dt()
        cur.execute(
            "INSERT INTO xodimlar (tabel_raqami, ism_familiyasi, telefon, bo_lim_kodi, bo_lim_nomi, "
            "created_at, updated_at, created_by) VALUES (?,?,?,?,?,?,?,?)",
            (str(table_no), name, phone, kod, nom, created, created, admin_id),
        )
        new_xodim_ids.append(cur.lastrowid)
        table_no += 1

print(f"Yangi xodimlar: {len(new_xodim_ids)} (10 bo'lim)")
# ---------- 2. Qurilmalar ----------
MODELS = {
    "Notebook": ["Lenovo ThinkPad X1 Carbon", "HP ProBook 450 G10", "Dell Latitude 5440", "ASUS VivoBook 15", "Acer TravelMate P2"],
    "PC": ["HP ProDesk 400 G9", "Dell OptiPlex 7010", "Lenovo ThinkCentre M75q", "HP EliteDesk 800 G5"],
    "Printer": ["Canon MF3010", "Epson L3250", "HP LaserJet M141a", "Xerox WorkCentre 3215"],
    "Projector": ["Epson EB-X51", "BenQ MW560", "ViewSonic PA503S"],
    "Skaner": ["Epson Perfection V600", "Canon LiDE 120", "Fujitsu fi-7160"],
    "Tablet": ["Samsung Galaxy Tab A8", "Lenovo Tab M10", "Xiaomi Pad 5"],
    "Monitor": ["LG 24MK430", 'Samsung 24" FHD', "Dell P2422H", "AOC 24B2XH"],
    "Ruter": ["TP-Link Archer C6", "Keenetic Giga KN-1810", "Mikrotik hAP ac"],
    "Switch": ["TP-Link TL-SF1005D", "D-Link DES-1008D", "HPE 1810-8G"],
    "Kamera": ["Hikvision DS-2CD1023", "Dahua IPC-HFW1239"],
    "IP-telefon": ["Yealink T41P", "Gigaset C430 IP", "Grandstream GXP2170"],
    "UPS": ["APC Back-UPS 650", "Eaton 5P650i", "CyberPower CP650"],
}

statuses = (["berilgan"] * 46) + (["qaytarilgan"] * 26) + (["hisobdan_chiqarilgan"] * 12)
random.shuffle(statuses)

new_qurilma_ids = []
seq = 0
for turi, model_list in MODELS.items():
    for _ in range(7):
        seq += 1
        status = statuses[seq - 1]
        created = rand_dt()
        cur.execute(
            "INSERT INTO qurilmalar (turi, modeli, seria_raqami, inventar_raqami, berilgan_sana, status, "
            "created_at, updated_at, created_by) VALUES (?,?,?,?,?,?,?,?,?)",
            (
                turi,
                random.choice(model_list),
                f"SN-{random.randint(100000, 999999)}",
                f"INV-6{seq:04d}",
                rand_date(),
                status,
                created,
                created,
                admin_id,
            ),
        )
        new_qurilma_ids.append((cur.lastrowid, status))

print(f"Yangi qurilmalar: {len(new_qurilma_ids)} (12 tur)")

# ---------- 3. Taqsimotlar ----------
# Eski xodimlardan bir qanchasiga ham beramiz (dashboard'da eski bo'limlar ham chiqsin)
cur.execute("SELECT id FROM xodimlar WHERE id NOT IN (%s)" % ",".join("?" * len(new_xodim_ids)), new_xodim_ids)
old_xodim_ids = [r[0] for r in cur.fetchall()]

berilgan = [qid for qid, st in new_qurilma_ids if st == "berilgan"]
qaytarilgan = [qid for qid, st in new_qurilma_ids if st == "qaytarilgan"]
hisobdan = [qid for qid, st in new_qurilma_ids if st == "hisobdan_chiqarilgan"]
random.shuffle(berilgan)
random.shuffle(qaytarilgan)
random.shuffle(hisobdan)

# 32 tani yangi xodimlarga (tasodifiy tartibda), 8 tani eski xodimlarga,
# qolgan 6 tani yangi xodimlarning ikkinchi qurilmasi sifatida
yangi_navbat = list(new_xodim_ids)
random.shuffle(yangi_navbat)
target_ids = (
    yangi_navbat[:32]
    + random.sample(old_xodim_ids, min(8, len(old_xodim_ids)))
    + random.sample(yangi_navbat, 6)
)

n_taqsimot = 0
for qid, xid in zip(berilgan, target_ids):
    cur.execute(
        "INSERT INTO taqsimotlar (xodim_id, qurilma_id, vaqt, created_by) VALUES (?,?,?,?)",
        (xid, qid, rand_dt(), admin_id),
    )
    n_taqsimot += 1

for qid in qaytarilgan:
    cur.execute(
        "INSERT INTO taqsimotlar (xodim_id, qurilma_id, vaqt, created_by, updated_by) VALUES (?,?,?,?,?)",
        (random.choice(new_xodim_ids), qid, rand_dt(), admin_id, admin_id),
    )
    n_taqsimot += 1

for qid in hisobdan:
    if random.random() < 0.5:
        cur.execute(
            "INSERT INTO taqsimotlar (xodim_id, qurilma_id, vaqt, created_by) VALUES (?,?,?,?)",
            (random.choice(new_xodim_ids), qid, rand_dt(), admin_id),
        )
        n_taqsimot += 1

conn.commit()
print(f"Taqsimot yozuvlari: {n_taqsimot}")

# ---------- 4. Jami hisobot ----------
for table in ("qurilmalar", "xodimlar", "taqsimotlar"):
    cur.execute(f"SELECT COUNT(*) FROM {table}")
    print(f"{table} jami: {cur.fetchone()[0]}")
cur.execute("SELECT COUNT(DISTINCT turi) FROM qurilmalar")
print(f"Qurilma turlari jami: {cur.fetchone()[0]}")
cur.execute("SELECT COUNT(DISTINCT bo_lim_nomi) FROM xodimlar")
print(f"Bo'limlar jami (xodimlar orasida): {cur.fetchone()[0]}")

conn.close()
print("TAYYOR")