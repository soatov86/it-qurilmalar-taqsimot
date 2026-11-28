"""Qurilma tarixi + status funksiyalari tekshiruvi."""
import os
import re
import sqlite3
import requests

BASE = "http://127.0.0.1:8000"
DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "it_hisobot.db")
results = []


def check(name, cond, extra=""):
    status = "PASS" if cond else "FAIL"
    results.append((status, name))
    print(f"[{status}] {name} {extra}", flush=True)


# ---------- 1. DB: status ustuni ----------
c = sqlite3.connect(DB)
cols = [r[1] for r in c.execute("PRAGMA table_info(qurilmalar)").fetchall()]
check("qurilmalar.status ustuni bor", "status" in cols)
stats = dict(c.execute("SELECT status, COUNT(*) FROM qurilmalar GROUP BY status").fetchall())
print(f"     DB statuslar: {stats}", flush=True)
faol = c.execute(
    "SELECT COUNT(*) FROM taqsimotlar t "
    "WHERE t.id = (SELECT MAX(t2.id) FROM taqsimotlar t2 WHERE t2.qurilma_id = t.qurilma_id) "
    "AND t.qurilma_id IN (SELECT id FROM qurilmalar WHERE status = 'berilgan')"
).fetchone()[0]
check("Faol taqsimotlar == 'berilgan' qurilmalar", faol == stats.get("berilgan", 0),
      f"(faol={faol}, berilgan={stats.get('berilgan', 0)})")
# Boshlang'ich holat snapshot (tozalashdan keyin solishtirish uchun)
init_stats = dict(stats)
init_faol = faol
init_taqsimot_son = c.execute("SELECT COUNT(*) FROM taqsimotlar").fetchone()[0]
c.close()

# ---------- 2. Admin login ----------
s = requests.Session()
r = s.post(BASE + "/login", data={"login": "admin", "password": "admin"}, allow_redirects=False)
check("Admin login", r.status_code == 302 and "dashboard" in r.headers.get("Location", ""))

# ---------- 3. /taqsimot (Qurilmalar statusi) sahifasi ----------
r = s.get(BASE + "/taqsimot", timeout=10)
check("GET /taqsimot -> 200", r.status_code == 200, f"-> {r.status_code}")
check("Sarlavha 'Qurilmalar statusi'", "Qurilmalar statusi" in r.text)
check("Status ustuni bor", ">Status</span>" in r.text)
check("Berilgan badge bor", "Berilgan" in r.text)
check("Qaytarish status sahifasida YO'Q (tarixga ko'chdi)", 'onclick="openQaytarish(' not in r.text)
check("Berish modali status sahifasida YO'Q (tarixga ko'chdi)", 'id="berish-modal"' not in r.text)
check("Qaytarish modali status sahifasida YO'Q", 'id="qaytarish-modal"' not in r.text)
check("Hisobdan chiqarish tugmasi status sahifasida YO'Q (tarixga ko'chdi)", 'onclick="hisobChiqarish(' not in r.text)
check("Ustun filtrlari bor (eski search olib tashlangan)", 'class="col-filter"' in r.text and 'id="search-taqsimot"' not in r.text)
check("Paginatsiya init", "initDataTable('taqsimot', 10)" in r.text)
rows = re.findall(r"<td>(\d{6})</td>", r.text)
check("Eng yangi inventar (403010) ro'yxatda", "403010" in rows, f"birinchi 3: {rows[:3]}")
check("Navda 'Qurilmalar statusi' havolasi", ">Qurilmalar statusi</a>" in r.text)

# ---------- 4. /qurilmalar + dashboard ----------
r = s.get(BASE + "/qurilmalar", timeout=10)
check("GET /qurilmalar -> 200", r.status_code == 200, f"-> {r.status_code}")
check("Qurilmalarda Status ustuni", ">Status</span>" in r.text)
check("Eski 'Band' badge yo'q", ">Band</span>" not in r.text)
r = s.get(BASE + "/dashboard", timeout=10)
check("GET /dashboard -> 200", r.status_code == 200, f"-> {r.status_code}")
check("Dashboard'da 'Hisobdan chiqarilgan' kartasi", "Hisobdan chiqarilgan" in r.text)

# ---------- 5. Hayot sikli: qaytarish -> berish -> qaytarish -> hisobdan chiqarish ----------
c = sqlite3.connect(DB)
t1 = c.execute(
    "SELECT t.id, t.qurilma_id FROM taqsimotlar t "
    "WHERE t.id = (SELECT MAX(t2.id) FROM taqsimotlar t2 WHERE t2.qurilma_id = t.qurilma_id) "
    "AND t.qurilma_id IN (SELECT id FROM qurilmalar WHERE status = 'berilgan') "
    "ORDER BY t.id LIMIT 1"
).fetchone()
c.close()
tid1, qid = t1

# 5a. Qaytarish -> status 'qaytarilgan'
r = s.post(BASE + f"/taqsimot/{tid1}/qaytarish",
           data={"vaqt": "2026-11-25", "izoh": "Test qaytarish"},
           timeout=10, allow_redirects=False)
check("5a. POST qaytarish -> 302 (xatosiz)", r.status_code == 302 and "kind=error" not in r.headers.get("Location", ""),
      f"-> {r.headers.get('Location')}")
c = sqlite3.connect(DB)
st = c.execute("SELECT status FROM qurilmalar WHERE id=?", (qid,)).fetchone()[0]
c.close()
check("5a. Status 'qaytarilgan' bo'ldi", st == "qaytarilgan", f"(status={st})")
r = s.get(BASE + "/taqsimot", timeout=10)
check("5a. 'Qaytarilgan' badge chiqdi", "Qaytarilgan</span>" in r.text)

# 5b. Berish -> status 'berilgan'
r = s.post(BASE + "/taqsimot/berish",
           data={"xodim_id": 1, "qurilma_id": qid, "vaqt": "2026-11-25", "izoh": "Test berish"},
           timeout=10, allow_redirects=False)
check("5b. POST berish -> 302 (xatosiz)", r.status_code == 302 and "kind=error" not in r.headers.get("Location", ""),
      f"-> {r.headers.get('Location')}")
c = sqlite3.connect(DB)
st = c.execute("SELECT status FROM qurilmalar WHERE id=?", (qid,)).fetchone()[0]
tid2 = c.execute(
    "SELECT id FROM taqsimotlar WHERE qurilma_id=? "
    "AND id = (SELECT MAX(id) FROM taqsimotlar WHERE qurilma_id=?) "
    "AND (SELECT status FROM qurilmalar WHERE id=?) = 'berilgan'",
    (qid, qid, qid),
).fetchone()[0]
c.close()
check("5b. Status 'berilgan' bo'ldi", st == "berilgan", f"(status={st})")

# 5c. Qayta qaytarish -> 'qaytarilgan'
r = s.post(BASE + f"/taqsimot/{tid2}/qaytarish",
           data={"vaqt": "2026-11-25"},
           timeout=10, allow_redirects=False)
check("5c. Qayta qaytarish -> 302", r.status_code == 302 and "kind=error" not in r.headers.get("Location", ""))
c = sqlite3.connect(DB)
st = c.execute("SELECT status FROM qurilmalar WHERE id=?", (qid,)).fetchone()[0]
c.close()
check("5c. Status yana 'qaytarilgan'", st == "qaytarilgan", f"(status={st})")

# 5d. Hisobdan chiqarish
r = s.post(BASE + f"/qurilmalar/{qid}/hisobdan_chiqarish", timeout=10, allow_redirects=False)
check("5d. POST hisobdan_chiqarish -> 302 (xatosiz)", r.status_code == 302 and "kind=error" not in r.headers.get("Location", ""),
      f"-> {r.headers.get('Location')}")
c = sqlite3.connect(DB)
st = c.execute("SELECT status FROM qurilmalar WHERE id=?", (qid,)).fetchone()[0]
c.close()
check("5d. Status 'hisobdan_chiqarilgan' bo'ldi", st == "hisobdan_chiqarilgan", f"(status={st})")
r = s.get(BASE + "/taqsimot", timeout=10)
check("5d. 'Hisobdan chiqarilgan' badge chiqdi", "Hisobdan chiqarilgan</span>" in r.text)

# 5e. Hisobdan chiqarilgan qurilmani qayta berish (adashib chiqarilganni tiklash)
r = s.post(BASE + "/taqsimot/berish",
           data={"xodim_id": 1, "qurilma_id": qid, "vaqt": "2026-11-25", "izoh": "Test tiklash"},
           timeout=10, allow_redirects=False)
check("5e. Hisobdan chiqarilgan qurilmani berib tiklash mumkin", "kind=error" not in r.headers.get("Location", ""),
      f"-> {r.headers.get('Location')}")
c = sqlite3.connect(DB)
st = c.execute("SELECT status FROM qurilmalar WHERE id=?", (qid,)).fetchone()[0]
# 5d (hisobdan chiqarish) va 5e (tiklash) yaratgan yozuvlar — 7-bo'limda tozalanadi
extra_tids = [row[0] for row in c.execute(
    "SELECT id FROM taqsimotlar WHERE qurilma_id=? AND id > ?", (qid, tid2)).fetchall()]
c.close()
check("5e. Tiklangandan keyin status 'berilgan'", st == "berilgan", f"(status={st})")

# ---------- 6. Yangi qurilma -> status 'qaytarilgan' ----------
r = s.post(BASE + "/qurilmalar/create",
           data={"turi": "Notebook", "modeli": "Test Status NB", "seria_raqami": "SN-TEST-STATUS", "inventar_raqami": "999001"},
           timeout=10, allow_redirects=False)
check("6. POST /qurilmalar/create (test) -> 302", r.status_code == 302 and "kind=error" not in r.headers.get("Location", ""),
      f"-> {r.headers.get('Location')}")
c = sqlite3.connect(DB)
row = c.execute("SELECT id, status FROM qurilmalar WHERE inventar_raqami='999001'").fetchone()
c.close()
check("6. Yangi qurilma status 'qaytarilgan'", row and row[1] == "qaytarilgan", f"(row={row})")
if row:
    r = s.post(BASE + f"/qurilmalar/{row[0]}/delete", timeout=10, allow_redirects=False)
    check("6. Test qurilmasi o'chirildi", r.status_code == 302 and "kind=error" not in r.headers.get("Location", ""))

# ---------- 7. Tozalash: asl ma'lumotlarni tiklash ----------
c = sqlite3.connect(DB)
c.execute("DELETE FROM taqsimotlar WHERE id=?", (tid2,))
for _tid in extra_tids:
    c.execute("DELETE FROM taqsimotlar WHERE id=?", (_tid,))
c.execute("UPDATE qurilmalar SET status='berilgan' WHERE id=?", (qid,))
c.commit()
stats = dict(c.execute("SELECT status, COUNT(*) FROM qurilmalar GROUP BY status").fetchall())
faol = c.execute(
    "SELECT COUNT(*) FROM taqsimotlar t "
    "WHERE t.id = (SELECT MAX(t2.id) FROM taqsimotlar t2 WHERE t2.qurilma_id = t.qurilma_id) "
    "AND t.qurilma_id IN (SELECT id FROM qurilmalar WHERE status = 'berilgan')"
).fetchone()[0]
taqsimot_son = c.execute("SELECT COUNT(*) FROM taqsimotlar").fetchone()[0]
c.close()
check("7. Ma'lumotlar boshlang'ich holatga tiklandi",
      stats == init_stats and faol == init_faol and taqsimot_son == init_taqsimot_son,
      f"(stats={stats} vs {init_stats}; faol={faol}/{init_faol}; taqsimot={taqsimot_son}/{init_taqsimot_son})")

print("\n=== NATIJALAR ===")
passed = sum(1 for st, _ in results if st == "PASS")
print(f"{passed}/{len(results)} test o'tdi", flush=True)
for st, name in results:
    if st == "FAIL":
        print(f"  [FAIL] {name}", flush=True)