"""Barcha bo'sh qurilmalarni har xil xodimlarga taqsimlaydi."""
import os
import sqlite3
from datetime import date

import requests

BASE = "http://127.0.0.1:8000"
DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "it_hisobot.db")

s = requests.Session()
r = s.post(BASE + "/login", data={"login": "admin", "password": "admin"}, allow_redirects=False)
assert "dashboard" in r.headers.get("Location", ""), "Admin login muvaffaqiyatsiz"
print("Admin login OK")

# DB'dan ma'lumot
c = sqlite3.connect(DB)
qurilmalar = c.execute("SELECT id, inventar_raqami, turi, modeli FROM qurilmalar ORDER BY id").fetchall()
xodimlar = c.execute("SELECT id, tabel_raqami, ism_familiyasi FROM xodimlar ORDER BY id").fetchall()
band_qurilmalar = {
    row[0]
    for row in c.execute(
        "SELECT id FROM qurilmalar WHERE status = 'berilgan'"
    ).fetchall()
}
band_xodimlar = {
    row[0]
    for row in c.execute(
        "SELECT t.xodim_id FROM taqsimotlar t "
        "WHERE t.id = (SELECT MAX(t2.id) FROM taqsimotlar t2 WHERE t2.qurilma_id = t.qurilma_id) "
        "AND t.qurilma_id IN (SELECT id FROM qurilmalar WHERE status = 'berilgan')"
    ).fetchall()
}
c.close()

bo_sh_qurilmalar = [q for q in qurilmalar if q[0] not in band_qurilmalar]
bo_sh_xodimlar = [x for x in xodimlar if x[0] not in band_xodimlar]

print(f"Bo'sh qurilmalar: {len(bo_sh_qurilmalar)}, bo'sh xodimlar: {len(bo_sh_xodimlar)}")

sana = date.today().isoformat()
ok, xato = 0, 0
for qurilma, xodim in zip(bo_sh_qurilmalar, bo_sh_xodimlar):
    qid, inventar, turi, modeli = qurilma
    xid, tabel, ism = xodim
    r = s.post(
        BASE + "/taqsimot/berish",
        data={
            "xodim_id": xid,
            "qurilma_id": qid,
            "vaqt": sana,
            "izoh": "Mass taqsimot",
        },
        timeout=10,
        allow_redirects=False,
    )
    loc = r.headers.get("Location", "")
    if r.status_code == 302 and "kind=error" not in loc:
        ok += 1
        print(f"[OK] {inventar} ({turi} {modeli}) -> {tabel} {ism}")
    else:
        xato += 1
        print(f"[XATO] {inventar} -> {ism}: {loc}")

print(f"\nNatija: {ok} ta qurilma taqsimlandi, xatolar: {xato}")
