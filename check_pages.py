"""Ikki alohida sahifa: Qurilmalar statusi + Qurilmalar tarixi."""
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


s = requests.Session()
r = s.post(BASE + "/login", data={"login": "admin", "password": "admin"}, allow_redirects=False)
check("Admin login", r.status_code == 302 and "dashboard" in r.headers.get("Location", ""))

# ---------- 1. Qurilmalar statusi sahifasi ----------
r = s.get(BASE + "/taqsimot", timeout=10)
check("GET /taqsimot -> 200", r.status_code == 200, f"-> {r.status_code}")
check("Sarlavha 'Qurilmalar statusi'", "Qurilmalar statusi" in r.text)
check("Status ustuni bor", ">Status</span>" in r.text)
check("Har qatorda 'Tarix' tugmasi bor", 'href="/taqsimot/tarix?q=' in r.text)
check("Navda 'Qurilmalar statusi'", ">Qurilmalar statusi</a>" in r.text)
check("Navda 'Qurilmalar tarixi'", ">Qurilmalar tarixi</a>" in r.text)

# 1 qurilma = 1 qator: data qatorlar soni == qurilmalar soni
c = sqlite3.connect(DB)
qurilma_son = c.execute("SELECT COUNT(*) FROM qurilmalar").fetchone()[0]
c.close()
# Jadval server tomonda sahifalanadi: jami qatorlar soni data-total atributida
m = re.search(r'id="table-taqsimot"[^>]*data-total="(\d+)"', r.text)
status_rows = int(m.group(1)) if m else -1
check("Status sahifasida 1 qurilma = 1 qator", status_rows == qurilma_son,
      f"(qator={status_rows}, qurilma={qurilma_son})")

# ---------- 2. Qurilmalar tarixi sahifasi ----------
r = s.get(BASE + "/taqsimot/tarix", timeout=10)
check("GET /taqsimot/tarix -> 200", r.status_code == 200, f"-> {r.status_code}")
check("Sarlavha 'Qurilmalar tarixi'", "Qurilmalar tarixi" in r.text)
check("Qaytish havolasi bor", 'href="/taqsimot"' in r.text and "Qurilmalar statusi" in r.text)
check("Ustun filtrlari bor (eski search olib tashlangan)", 'class="col-filter"' in r.text and 'id="search-tarix"' not in r.text)
check("Paginatsiya init", "initDataTable('tarix', 10)" in r.text)
check("?q= prefilt skripti bor", "URLSearchParams" in r.text)
check("Vaqt va Status ustunlari bor", ">Vaqt</span>" in r.text and ">Status</span>" in r.text)
check("Izoh ustuni bor", ">Izoh</span>" in r.text)
check("'Tarix yaratish' tugmasi bor (admin)", 'onclick="openTarixModal()"' in r.text and "Tarix yaratish" in r.text)
check("Tarix modali bor", 'id="tarix-modal"' in r.text)
check("Amal select bor", 'id="tarix-amal"' in r.text)
check("Berish guruhi bor", 'id="group-berish"' in r.text)
check("Qaytarish guruhi bor", 'id="group-qaytarish"' in r.text)
check("Hisob guruhi bor", 'id="group-hisob"' in r.text)
check("Berish: qurilma select bor", 'name="qurilma_id"' in r.text)
check("Berish: xodim select bor", 'name="xodim_id"' in r.text)
check("Qaytarish: qurilma autocomplete bor", 'id="qaytarish_qurilma_input"' in r.text)
check("Hisob: qurilma autocomplete bor", 'id="hisob_qurilma_input"' in r.text)
check("Formada next=/taqsimot/tarix", 'name="next" value="/taqsimot/tarix"' in r.text)
check("JS: berish action /taqsimot/berish", "'/taqsimot/berish'" in r.text)
check("JS: hisob action /hisobdan_chiqarish", "/hisobdan_chiqarish" in r.text)
check("'Amallar' ustuni YO'Q (qaytarish modalda)", ">Amallar</th>" not in r.text)
check("Jadvalda qaytarish tugmasi YO'Q", "openTarixModal('qaytarish'," not in r.text)

# Tarixda 1 qurilma bir necha marta ko'rinishi kerak (agar bir qurilma 2+ marta berilgan bo'lsa)
c = sqlite3.connect(DB)
multi = c.execute(
    "SELECT qurilma_id, COUNT(*) c FROM taqsimotlar GROUP BY qurilma_id HAVING c > 1"
).fetchall()
total_yozuv = c.execute("SELECT COUNT(*) FROM taqsimotlar").fetchone()[0]
c.close()
# Har bir taqsimot yozuvi = 1 qator (berilgan va qaytarilgan vaqtlar bir qatorda)
expected_rows = total_yozuv
# Jadval server tomonda sahifalanadi: jami yozuvlar soni data-total atributida
m = re.search(r'id="table-tarix"[^>]*data-total="(\d+)"', r.text)
data_rows = int(m.group(1)) if m else -1
check("Tarixda jami yozuvlar soni to'g'ri", data_rows == expected_rows,
      f"(sahifada={data_rows}, kutilgan={expected_rows} [yozuv={total_yozuv}])")
print(f"     (1+ marta berilgan qurilmalar: {len(multi)} ta)", flush=True)

# ---------- 3. Status sahifasidan Tarix tugmasi orqali qurilma tarixi ----------
# Birinchi qurilmaning inventar raqamini olib, tarix sahifasiga q parametri bilan boramiz
c = sqlite3.connect(DB)
inv = c.execute("SELECT inventar_raqami FROM qurilmalar ORDER BY id DESC LIMIT 1").fetchone()[0]
qid = c.execute("SELECT id FROM qurilmalar WHERE inventar_raqami=?", (inv,)).fetchone()[0]
q_yozuv = c.execute("SELECT COUNT(*) FROM taqsimotlar WHERE qurilma_id=?", (qid,)).fetchone()[0]
c.close()
r = s.get(BASE + f"/taqsimot/tarix?q={inv}", timeout=10)
check(f"GET /taqsimot/tarix?q={inv} -> 200", r.status_code == 200, f"-> {r.status_code}")
check("Qidiruv qatoriga q parametri yoziladi (JS)", f"params.get('q')" in r.text)
print(f"     ({inv} qurilmasi DB'da {q_yozuv} marta berilgan)", flush=True)

# ---------- 3b. Funksional: tarix modali orqali berish -> qaytarish -> hisob ----------
c = sqlite3.connect(DB)
bos = c.execute("SELECT id, inventar_raqami FROM qurilmalar WHERE status='qaytarilgan' LIMIT 1").fetchone()
c.close()
if bos:
    bid, binv = bos
    # 1) Berish
    r = s.post(BASE + "/taqsimot/berish",
               data={"qurilma_id": bid, "xodim_id": 1, "vaqt": "2026-11-25",
                     "izoh": "Tarixdan berish", "next": "/taqsimot/tarix"},
               timeout=10, allow_redirects=False)
    loc = r.headers.get("Location", "")
    check("Berish (tarix modali) -> /taqsimot/tarix ga redirect",
          r.status_code == 302 and loc.startswith("/taqsimot/tarix"), f"-> {loc}")
    c = sqlite3.connect(DB)
    st = c.execute("SELECT status FROM qurilmalar WHERE id=?", (bid,)).fetchone()[0]
    tid = c.execute(
    "SELECT id FROM taqsimotlar WHERE qurilma_id=? "
    "AND id = (SELECT MAX(id) FROM taqsimotlar WHERE qurilma_id=?) "
    "AND (SELECT status FROM qurilmalar WHERE id=?) = 'berilgan'",
    (bid, bid, bid),
).fetchone()
    c.close()
    check("Berilgandan keyin status 'berilgan'", st == "berilgan", f"(status={st})")
    if tid:
        # 2) Qaytarish
        r2 = s.post(BASE + f"/taqsimot/{tid[0]}/qaytarish",
                    data={"vaqt": "2026-11-25", "next": "/taqsimot/tarix"},
                    timeout=10, allow_redirects=False)
        loc2 = r2.headers.get("Location", "")
        check("Qaytarish (tarix modali) -> /taqsimot/tarix ga redirect",
              r2.status_code == 302 and loc2.startswith("/taqsimot/tarix"), f"-> {loc2}")
        # 3) Hisobdan chiqarish
        r3 = s.post(BASE + f"/qurilmalar/{bid}/hisobdan_chiqarish",
                    data={"next": "/taqsimot/tarix"},
                    timeout=10, allow_redirects=False)
        loc3 = r3.headers.get("Location", "")
        check("Hisobdan chiqarish (tarix modali) -> /taqsimot/tarix ga redirect",
              r3.status_code == 302 and loc3.startswith("/taqsimot/tarix"), f"-> {loc3}")
        c = sqlite3.connect(DB)
        st3 = c.execute("SELECT status FROM qurilmalar WHERE id=?", (bid,)).fetchone()[0]
        c.close()
        check("Hisobdan chiqarilgandan keyin 'hisobdan_chiqarilgan'", st3 == "hisobdan_chiqarilgan", f"(status={st3})")
        # Tozalash: taqsimot yozuvini o'chirib, statusni boshlang'ich holatga qaytaramiz
        c = sqlite3.connect(DB)
        c.execute("DELETE FROM taqsimotlar WHERE id=?", (tid[0],))
        c.execute("UPDATE qurilmalar SET status='qaytarilgan' WHERE id=?", (bid,))
        c.commit()
        st4 = c.execute("SELECT status FROM qurilmalar WHERE id=?", (bid,)).fetchone()[0]
        c.close()
        check("Tozalash: status 'qaytarilgan' bo'ldi", st4 == "qaytarilgan", f"(status={st4})")
else:
    check("Funksional test (bo'sh qurilma yo'q - skip)", True, "(skip)")

# ---------- 4. Huquq (403) ----------
# Foydalanuvchi yaratib, taqsimot huquqsizligini tekshiramiz (avval eski nusxani o'chiramiz)
c = sqlite3.connect(DB)
c.execute("DELETE FROM permissions WHERE user_id IN (SELECT id FROM users WHERE login='tarixtest')")
c.execute("DELETE FROM users WHERE login='tarixtest'")
c.commit()
c.close()
r = s.post(BASE + "/admin/users/create",
           data={"login": "tarixtest", "password": "pass123", "full_name": "Tarix Test", "role": "user"},
           timeout=10, allow_redirects=False)
check("Test user yaratildi", r.status_code == 302 and "kind=error" not in r.headers.get("Location", ""),
      f"-> {r.headers.get('Location')}")
s2 = requests.Session()
s2.post(BASE + "/login", data={"login": "tarixtest", "password": "pass123"}, allow_redirects=False)
r = s2.get(BASE + "/taqsimot", timeout=10)
check("Huquqsiz user /taqsimot -> 403", r.status_code == 403, f"-> {r.status_code}")
r = s2.get(BASE + "/taqsimot/tarix", timeout=10)
check("Huquqsiz user /taqsimot/tarix -> 403", r.status_code == 403, f"-> {r.status_code}")

print("\n=== NATIJALAR ===")
passed = sum(1 for st, _ in results if st == "PASS")
print(f"{passed}/{len(results)} test o'tdi", flush=True)
for st, name in results:
    if st == "FAIL":
        print(f"  [FAIL] {name}", flush=True)