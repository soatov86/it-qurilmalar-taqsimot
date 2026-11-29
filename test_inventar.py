"""Inventarizatsiya testlari: ro'yxat tuzish (filtrlar), skanerlash (inventar / seria / QR havola),
kutilmagan va noma'lum kodlar, bekor qilish, qurilma kartasidan belgilash, huquqlar, yakunlash,
qayta ochish, Excel, o'chirish va qurilma o'chirilganda hisobot saqlanishi.

Ishlab turgan serverga so'rov yuboradi (BASE). Server bilan bir xil DATA_DIR / DATABASE_URL bilan
ishga tushiring. Faqat sinov nusxasida ishga tushiring.
"""
import re
import sys
import time
from urllib.parse import unquote

import requests

import csrf_helper
import testdb

BASE = "http://127.0.0.1:8000"
results = []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(("PASS" if ok else "FAIL"), "-", name, detail)


def loc(r):
    return unquote(r.headers.get("Location", ""))


def one(sql, *args):
    con = testdb.connect()
    try:
        return con.execute(sql, args).fetchone()
    finally:
        con.close()


def rows_of(inv_id):
    con = testdb.connect()
    try:
        return con.execute("SELECT inventar_raqami, kutilgan, topildi, joy, xodim, modeli, qurilma_id "
                           "FROM inventarizatsiya_qatorlari WHERE inv_id=? ORDER BY inventar_raqami", (inv_id,)).fetchall()
    finally:
        con.close()


def login(user, password):
    s = requests.Session()
    r = s.post(BASE + "/login", data={"login": user, "password": password}, allow_redirects=False)
    return s, r


run = int(time.time() * 1000) % 10**6
T = f"InvT{run}"            # noyob tur — boshqa testlarning qurilmalari aralashmasin
T2 = f"InvU{run}"
B1, B2 = f"InvBolim1 {run}", f"InvBolim2 {run}"
inv_no = {k: f"INV{run}-{k}" for k in range(1, 6)}
sn = {k: f"INVSN{run}-{k}" for k in range(1, 6)}

admin, r = login("admin", "admin")
check("Admin login", r.status_code == 302)
# Avvalgi (yiqilgan) sinovdan qolgan ochiq inventarizatsiya bo'lsa — yakunlanadi
for (oid,) in testdb.connect().execute("SELECT id FROM inventarizatsiyalar WHERE holat='ochiq'", ()).fetchall():
    admin.post(BASE + f"/inventarizatsiya/{oid}/yakunlash", allow_redirects=False)

# ===================== Test ma'lumotlari =====================
xid = {}
for k, bolim in ((1, B1), (2, B2)):
    tabel = str((run + k) % 9000 + 1000)
    while one("SELECT 1 FROM xodimlar WHERE tabel_raqami=?", tabel):
        tabel = str((int(tabel) + 7) % 9000 + 1000)
    admin.post(BASE + "/xodimlar/create", data={"tabel_raqami": tabel, "ism_familiyasi": f"Inv Xodim{k}",
               "bo_lim_kodi": f"B{k}", "bo_lim_nomi": bolim}, allow_redirects=False)
    xid[k] = one("SELECT id FROM xodimlar WHERE tabel_raqami=?", tabel)[0]
qid = {}
for k in range(1, 6):
    admin.post(BASE + "/qurilmalar/create", data={"turi": T2 if k == 5 else T, "modeli": f"Model {k}",
               "seria_raqami": sn[k], "inventar_raqami": inv_no[k]}, allow_redirects=False)
    qid[k] = one("SELECT id FROM qurilmalar WHERE inventar_raqami=?", inv_no[k])[0]
for k in (1, 2):
    admin.post(BASE + "/taqsimot/berish", data={"xodim_id": xid[k], "qurilma_id": qid[k], "vaqt": "2026-03-01T10:00:00"},
               allow_redirects=False)
admin.post(BASE + f"/qurilmalar/{qid[4]}/hisobdan_chiqarish", allow_redirects=False)
check("0. Test ma'lumotlari: 2 xodim, 5 qurilma (2 berilgan, 1 omborda, 1 hisobdan chiqarilgan, 1 boshqa tur)",
      all(xid.values()) and all(qid.values())
      and one("SELECT status FROM qurilmalar WHERE id=?", qid[1])[0] == "berilgan"
      and one("SELECT status FROM qurilmalar WHERE id=?", qid[4])[0] == "hisobdan_chiqarilgan")

# ===================== 1. Boshlash =====================
r = admin.get(BASE + "/inventarizatsiya")
check("1a. Sahifa ochiladi, menyuda bor", r.status_code == 200 and 'href="/inventarizatsiya"' in r.text and "Yangi inventarizatsiya" in r.text)
r = admin.post(BASE + "/inventarizatsiya/create", data={"nomi": f"Test inv {run}", "qamrov": "hammasi", "turi": [T]},
               allow_redirects=False)
m = re.match(r"^/inventarizatsiya/(\d+)$", loc(r))
check("1b. Boshlandi -> natijalar sahifasi", m is not None, loc(r))
INV = int(m.group(1)) if m else 0
rows = {x[0]: x for x in rows_of(INV)}
check("1c. Ro'yxat: shu turdagi hisobdagi 3 ta qurilma (hisobdan chiqarilgan va boshqa tur yo'q)",
      set(rows) == {inv_no[1], inv_no[2], inv_no[3]}, sorted(rows))
check("1d. Boshlangandagi egasi nusxalandi", rows.get(inv_no[1]) and "Inv Xodim1" in (rows[inv_no[1]][4] or "")
      and rows.get(inv_no[3]) and rows[inv_no[3]][4] is None)
r = admin.post(BASE + "/inventarizatsiya/create", data={"nomi": "Ikkinchi", "qamrov": "hammasi"}, allow_redirects=False)
check("1e. Bittasi tugamaguncha yangisi boshlanmaydi", "kind=error" in loc(r) and "yakunlanmagan" in loc(r), loc(r))
r = admin.get(BASE + "/inventarizatsiya")
check("1f. Ro'yxat sahifasida joriy inventarizatsiya va progress", f"Test inv {run}" in r.text and "0 / 3" in r.text.replace("</strong>", ""))
admin.post(BASE + f"/qurilmalar/{qid[1]}/update", data={"turi": T, "modeli": "Model 1 yangi", "seria_raqami": sn[1],
           "inventar_raqami": inv_no[1]}, allow_redirects=False)
check("1g. Qurilma keyin o'zgartirilsa — hisobotdagi nusxa o'zgarmaydi",
      one("SELECT modeli FROM inventarizatsiya_qatorlari WHERE inv_id=? AND qurilma_id=?", INV, qid[1])[0] == "Model 1")

# ===================== 2. Skanerlash =====================
r = admin.get(BASE + f"/inventarizatsiya/{INV}/skaner")
check("2a. Skaner sahifasi", r.status_code == 200 and 'id="scan-kod"' in r.text and "BarcodeDetector" in r.text)


def skan(s, kod, joy="", inv=None):
    r = s.post(BASE + f"/inventarizatsiya/{inv or INV}/skan", data={"kod": kod, "joy": joy}, allow_redirects=False)
    try:
        return r.status_code, r.json()
    except ValueError:
        return r.status_code, {}


code, j = skan(admin, inv_no[1].lower(), "Xona 101")
check("2b. Inventar raqami (kichik harf) bilan topildi", code == 200 and j.get("natija") == "topildi"
      and j["st"]["topildi"] == 1 and j["qator"]["joy"] == "Xona 101", j)
code, j = skan(admin, sn[1])
check("2c. Seria raqami bilan qayta — 'avval belgilangan'", j.get("natija") == "oldin" and "admin" in j.get("xabar", ""), j)
code, j = skan(admin, f"https://10.0.0.5/q/{qid[2]}")
check("2d. QR havolasi bilan topildi", j.get("natija") == "topildi" and j["qator"]["inventar_raqami"] == inv_no[2], j)
code, j = skan(admin, inv_no[4])
check("2e. Hisobdan chiqarilgan qurilma — ro'yxatda yo'q edi, qo'shildi", j.get("natija") == "kutilmagan"
      and "Hisobdan chiqarilgan" in j.get("xabar", "") and j["st"]["kutilmagan"] == 1, j)
code, j = skan(admin, inv_no[5])
check("2f. Boshqa turdagi qurilma — ro'yxatda yo'q edi", j.get("natija") == "kutilmagan" and j["st"]["kutilmagan"] == 2, j)
code, j = skan(admin, "BUNDAY-YOQ-123")
check("2g. Noma'lum kod", j.get("natija") == "nomalum" and "BUNDAY-YOQ-123" in j.get("xabar", ""), j)
r = csrf_helper.raw_request(admin, "POST", BASE + f"/inventarizatsiya/{INV}/skan", data={"kod": inv_no[3]}, allow_redirects=False)
check("2h. CSRF tokensiz skan rad etiladi", r.status_code == 403)
st = one("SELECT COUNT(*) FROM inventarizatsiya_qatorlari WHERE inv_id=? AND topildi IS NOT NULL", INV)[0]
check("2i. Bazada 4 ta belgilangan (2 kutilgan + 2 kutilmagan)", st == 4, st)

# ===================== 3. Natijalar, filtr, Excel, bekor qilish =====================
r = admin.get(BASE + f"/inventarizatsiya/{INV}", params={"f0": "Topildi"})
check("3a. 'Topildi' filtri", r.status_code == 200 and inv_no[1] in r.text and inv_no[2] in r.text and inv_no[3] not in r.text)
r = admin.get(BASE + f"/inventarizatsiya/{INV}", params={"f0": "yo'q edi"})
check("3b. 'Ro'yxatda yo'q edi' filtri", inv_no[4] in r.text and inv_no[5] in r.text and inv_no[1] not in r.text)
r = admin.get(BASE + f"/inventarizatsiya/{INV}", params={"f0": "Kutilmoqda"})
check("3c. Hali topilmaganlar (ochiq paytda 'Kutilmoqda')", inv_no[3] in r.text and inv_no[1] not in r.text)
r = admin.get(BASE + f"/inventarizatsiya/{INV}", params={"f4": "Xona 101"})
check("3d. 'Topildi' ustuni: joy bo'yicha filtr", inv_no[1] in r.text and inv_no[2] not in r.text)
r = admin.get(BASE + f"/inventarizatsiya/{INV}", params={"f1": "Model 2"})
check("3d2. 'Qurilma' ustuni: modeli bo'yicha filtr", inv_no[2] in r.text and inv_no[3] not in r.text)
r = admin.get(BASE + f"/inventarizatsiya/{INV}", params={"f3": B1})
check("3d3. 'Kimda edi' ustuni: bo'lim bo'yicha filtr", inv_no[1] in r.text and inv_no[2] not in r.text)
r = admin.get(BASE + f"/inventarizatsiya/{INV}")
check("3d4. Jadval ishga tushiriladi (filtr va sahifalash), yig'ish tugmasi bor",
      "initDataTable('inv'" in r.text and 'id="inv-toggle"' in r.text)
# Har bir server jadvali sahifasida initDataTable bo'lishi kerak (aks holda filtr va sahifalash ishlamaydi)
missing = [p for p in ("/admin/audit", "/xodimlar", "/qurilmalar", "/taqsimot", "/taqsimot/tarix")
           if 'data-server="1"' in (t := admin.get(BASE + p).text) and "initDataTable(" not in t]
check("3d5. Barcha server jadvallari ishga tushiriladi", not missing, missing)
r = admin.get(BASE + f"/inventarizatsiya/{INV}/excel")
check("3e. Excel eksport", r.status_code == 200 and r.content[:2] == b"PK")
q_id = {x: one("SELECT id FROM inventarizatsiya_qatorlari WHERE inv_id=? AND inventar_raqami=?", INV, inv_no[x])[0] for x in (2, 4, 5)}
r = admin.post(BASE + f"/inventarizatsiya/{INV}/qator/{q_id[2]}/bekor", allow_redirects=False)
check("3f. Kutilgan qurilma belgisi bekor qilindi (qator qoladi)", "bekor" in loc(r)
      and one("SELECT topildi FROM inventarizatsiya_qatorlari WHERE id=?", q_id[2])[0] is None, loc(r))
admin.post(BASE + f"/inventarizatsiya/{INV}/qator/{q_id[4]}/bekor?next=/inventarizatsiya/{INV}%3Ff0%3DTopildi", allow_redirects=False)
check("3g. Kutilmagan qator bekor qilinsa — o'chiriladi",
      one("SELECT 1 FROM inventarizatsiya_qatorlari WHERE id=?", q_id[4]) is None)
r = admin.post(BASE + f"/inventarizatsiya/{INV}/qator/{q_id[5]}/bekor?next=//evil.example", allow_redirects=False)
check("3h. Tashqi 'next' e'tiborsiz", "evil" not in loc(r) and loc(r).startswith(f"/inventarizatsiya/{INV}"), loc(r))

# ===================== 4. Qurilma kartasi =====================
r = admin.get(BASE + f"/q/{qid[3]}")
check("4a. Kartada 'Topildi' tugmasi", f"/inventarizatsiya/{INV}/belgilash/{qid[3]}" in r.text)
r = admin.post(BASE + f"/inventarizatsiya/{INV}/belgilash/{qid[3]}", data={"joy": "Ombor"}, allow_redirects=False)
check("4b. Kartadan belgilandi", loc(r).startswith(f"/q/{qid[3]}?msg=") and "belgilandi" in loc(r), loc(r))
r = admin.get(BASE + f"/q/{qid[3]}")
check("4c. Kartada 'Topilgan' va joy", "Topilgan:" in r.text and "Ombor" in r.text and "/belgilash/" not in r.text)
r = admin.get(BASE + f"/q/{qid[5]}")
check("4d. Ro'yxatda yo'q qurilma kartasida ogohlantirish", "inv-card-status warn" in r.text and "/belgilash/" in r.text)

# ===================== 5. Huquqlar =====================
users = {}
for name, perms in (("v", ["view"]), ("e", ["view", "edit"]), ("e2", ["view", "edit"]), ("m", ["view", "add"])):
    login_ = f"inv{name}{run}"
    admin.post(BASE + "/admin/users/create", data={"login": login_, "password": "Inv-2026pass", "role": "user"},
               allow_redirects=False)
    uid = one("SELECT id FROM users WHERE login=?", login_)[0]
    admin.post(BASE + "/admin/permissions/save", data={"user_id": uid, **{f"perm_inventarizatsiya_{a}": "on" for a in perms}},
               allow_redirects=False)
    users[name] = (login_, uid)
sv, _r = login(users["v"][0], "Inv-2026pass")
se, _r = login(users["e"][0], "Inv-2026pass")
se2, _r = login(users["e2"][0], "Inv-2026pass")
sm, _r = login(users["m"][0], "Inv-2026pass")
r = sv.get(BASE + "/inventarizatsiya")
check("5a. Ko'rish huquqi: ro'yxat ochiladi, 'Yangi' tugmasi yo'q, menyuda bor", r.status_code == 200
      and "Yangi inventarizatsiya" not in r.text and 'href="/inventarizatsiya"' in r.text)
check("5b. Ko'rish huquqi: natijalar ochiladi", sv.get(BASE + f"/inventarizatsiya/{INV}").status_code == 200)
check("5c. Ko'rish huquqi: skaner yo'q", sv.get(BASE + f"/inventarizatsiya/{INV}/skaner", allow_redirects=False).status_code == 403)
code, j = skan(sv, inv_no[2])
check("5d. Ko'rish huquqi: skan rad etiladi", code == 403)
check("5e. Ko'rish huquqi: boshlay olmaydi", sv.post(BASE + "/inventarizatsiya/create", data={"nomi": "x"},
                                                     allow_redirects=False).status_code == 403)
check("5f. Ko'rish huquqi: o'chira olmaydi", sv.post(BASE + f"/inventarizatsiya/{INV}/delete",
                                                     allow_redirects=False).status_code == 403)
code, j = skan(se, inv_no[2], "Xona 202")
check("5g. Skanerlash huquqi: skanerlaydi, kim topgani yoziladi", j.get("natija") == "topildi"
      and j["qator"]["topgan"] == users["e"][0], j)
r = se.get(BASE + f"/q/{qid[2]}")
check("5h. Skanerlash huquqi bilan qurilma kartasi ochiladi (boshqa huquqsiz)", r.status_code == 200 and "Topilgan:" in r.text)
check("5i. Inventarizatsiya huquqi bo'lmagan foydalanuvchi uchun ochilmaydi",
      requests.Session().get(BASE + "/inventarizatsiya", allow_redirects=False).status_code == 302)
admin.post(BASE + f"/inventarizatsiya/{INV}/qator/{one('SELECT id FROM inventarizatsiya_qatorlari WHERE inv_id=? AND inventar_raqami=?', INV, inv_no[2])[0]}/bekor",
           allow_redirects=False)
check("5j. Faqat skanerlash huquqi: yakunlay olmaydi", se.post(BASE + f"/inventarizatsiya/{INV}/yakunlash",
                                                                allow_redirects=False).status_code == 403)
code, j = skan(sm, inv_no[2])
check("5k. Faqat boshlash/yakunlash huquqi: skanerlay olmaydi", code == 403)
r = admin.get(BASE + "/admin/permissions", params={"user_id": users["e"][1]})
check("5l. Huquqlar sahifasida inventarizatsiya amallari o'z nomi bilan",
      "Boshlash va yakunlash" in r.text and ">Skanerlash</small>" in r.text)
r = sm.get(BASE + f"/inventarizatsiya/{INV}")
check("5m. Boshlash/yakunlash huquqi: 'Yakunlash' tugmasi bor, 'Skanerlash' yo'q",
      f"/inventarizatsiya/{INV}/yakunlash" in r.text and f"/inventarizatsiya/{INV}/skaner" not in r.text)

# ===================== 6. Yakunlash va qayta ochish =====================
r = sm.post(BASE + f"/inventarizatsiya/{INV}/yakunlash", allow_redirects=False)
check("6a. Yakunlandi (boshlash/yakunlash huquqi bilan)", "yakunlandi" in loc(r) and one("SELECT holat FROM inventarizatsiyalar WHERE id=?", INV)[0] == "yakunlangan", loc(r))
code, j = skan(admin, inv_no[2])
check("6b. Yakunlangandan so'ng skan qabul qilinmaydi", code == 409 and j.get("natija") == "yopiq", (code, j))
r = admin.get(BASE + f"/inventarizatsiya/{INV}", params={"f0": "Topilmadi"})
check("6c. Natija: topilmadi — faqat skanerlanmagan qurilma", inv_no[2] in r.text and inv_no[1] not in r.text and inv_no[3] not in r.text)
aud = one("SELECT ozgarishlar FROM audit_jurnali WHERE amal='inv_yakunlash' AND obyekt_id=? ORDER BY id DESC", INV)
check("6d. Auditda yakunlash va natija", aud is not None and '"topildi": [null, 2]' in aud[0] and '"topilmadi": [null, 1]' in aud[0]
      and '"kutilmagan": [null, 0]' in aud[0], aud)  # 3h da kutilmagan qator ham bekor qilingan
check("6e. Skaner sahifasi yopiq inventarizatsiyada natijalarga qaytaradi",
      admin.get(BASE + f"/inventarizatsiya/{INV}/skaner", allow_redirects=False).headers.get("Location") == f"/inventarizatsiya/{INV}")
r = sm.post(BASE + f"/inventarizatsiya/{INV}/ochish", allow_redirects=False)
check("6f. Qayta ochildi", one("SELECT holat FROM inventarizatsiyalar WHERE id=?", INV)[0] == "ochiq", loc(r))
code, j = skan(admin, sn[2])
check("6g. Qayta ochilgach skanerlash ishlaydi", j.get("natija") == "topildi", j)
admin.post(BASE + f"/inventarizatsiya/{INV}/yakunlash", allow_redirects=False)

# ===================== 7. Filtrlar: bo'lim va omborda =====================
r = admin.post(BASE + "/inventarizatsiya/create", data={"nomi": f"Bolim {run}", "qamrov": "hammasi", "bolim": B1, "turi": [T]},
               allow_redirects=False)
INV2 = int(loc(r).rsplit("/", 1)[-1]) if re.search(r"/\d+$", loc(r)) else 0
check("7a. Bo'lim filtri: faqat shu bo'lim xodimidagi qurilma", [x[0] for x in rows_of(INV2)] == [inv_no[1]], rows_of(INV2))
admin.post(BASE + f"/inventarizatsiya/{INV2}/yakunlash", allow_redirects=False)
r = sm.post(BASE + "/inventarizatsiya/create", data={"nomi": f"Ombor {run}", "qamrov": "omborda", "turi": [T, T2],
            "ishtirokchi": [users["e2"][1], users["v"][1]]}, allow_redirects=False)
INV3 = int(loc(r).rsplit("/", 1)[-1]) if re.search(r"/\d+$", loc(r)) else 0
check("7b. Omborda filtri: qaytarilgan qurilmalar (ikki tur)", sorted(x[0] for x in rows_of(INV3)) == [inv_no[3], inv_no[5]],
      rows_of(INV3))

# ===================== 7x. Ishtirokchilar =====================
def ishtirokchilar(inv_id):
    return sorted(r[0] for r in testdb.connect().execute(
        "SELECT user_id FROM inventarizatsiya_ishtirokchilari WHERE inv_id=?", (inv_id,)).fetchall())


check("7c. Ishtirokchi saqlandi (skanerlash huquqi yo'q foydalanuvchi qo'shilmadi)", ishtirokchilar(INV3) == [users["e2"][1]],
      ishtirokchilar(INV3))
code, j = skan(se, inv_no[3], inv=INV3)
check("7d. Ishtirokchi bo'lmagan skanerlovchi rad etiladi", code == 403)
check("7e. ... skaner sahifasi ham", se.get(BASE + f"/inventarizatsiya/{INV3}/skaner", allow_redirects=False).status_code == 403)
r = se.get(BASE + f"/q/{qid[3]}")
check("7f. ... qurilma kartasida inventarizatsiya bloki yo'q", r.status_code == 200 and "/belgilash/" not in r.text
      and 'id="inventarizatsiya"' not in r.text)
check("7g. ... ro'yxatda 'Skanerlash' tugmasi yo'q", f"/inventarizatsiya/{INV3}/skaner" not in se.get(BASE + "/inventarizatsiya").text)
code, j = skan(se2, inv_no[3], inv=INV3)
check("7h. Ishtirokchi skanerlaydi", j.get("natija") == "topildi", j)
check("7i. Ishtirokchi kartada belgilaydi", f"/inventarizatsiya/{INV3}/belgilash/{qid[5]}" in se2.get(BASE + f"/q/{qid[5]}").text)
check("7j. Admin har doim skanerlay oladi", skan(admin, sn[5], inv=INV3)[1].get("natija") == "topildi")
r = admin.get(BASE + f"/inventarizatsiya/{INV3}")
check("7k. Natijalar sahifasida ishtirokchilar", users["e2"][0] in r.text and 'id="ishtirokchilar"' in r.text)
check("7l. Skanerlovchi ishtirokchilarni o'zgartira olmaydi",
      se.post(BASE + f"/inventarizatsiya/{INV3}/ishtirokchilar", data={"ishtirokchi": [users["e"][1]]},
              allow_redirects=False).status_code == 403)
r = sm.post(BASE + f"/inventarizatsiya/{INV3}/ishtirokchilar", data={"ishtirokchi": [users["e"][1]]}, allow_redirects=False)
check("7m. Ishtirokchilar almashtirildi", "saqlandi" in loc(r) and ishtirokchilar(INV3) == [users["e"][1]], loc(r))
check("7n. Endi yangi ishtirokchi skanerlay oladi, eskisi yo'q",
      skan(se, inv_no[3], inv=INV3)[1].get("natija") == "oldin" and skan(se2, inv_no[3], inv=INV3)[0] == 403)
aud = one("SELECT ozgarishlar FROM audit_jurnali WHERE obyekt='inventarizatsiya' AND obyekt_id=? AND amal='ozgartirish' ORDER BY id DESC", INV3)
check("7o. Auditda ishtirokchilar o'zgarishi", aud and users["e2"][0] in aud[0] and users["e"][0] in aud[0], aud)
sm.post(BASE + f"/inventarizatsiya/{INV3}/ishtirokchilar", data={}, allow_redirects=False)
check("7p. Hech kim tanlanmasa — hamma skanerlovchi", ishtirokchilar(INV3) == [] and skan(se2, inv_no[3], inv=INV3)[1].get("natija") == "oldin")
admin.post(BASE + f"/inventarizatsiya/{INV3}/yakunlash", allow_redirects=False)

# ===================== 8. O'chirish =====================
r = admin.post(BASE + f"/inventarizatsiya/{INV3}/delete", allow_redirects=False)
check("8a. O'chirildi (qatorlari bilan)", "o'chirildi" in loc(r) and one("SELECT 1 FROM inventarizatsiyalar WHERE id=?", INV3) is None
      and not rows_of(INV3), loc(r))
check("8b. Auditda o'chirish", one("SELECT 1 FROM audit_jurnali WHERE amal='ochirish' AND obyekt='inventarizatsiya' AND obyekt_id=?", INV3))

# ===================== Tozalash =====================
for k in range(1, 6):
    for (t_id,) in testdb.connect().execute("SELECT id FROM taqsimotlar WHERE qurilma_id=? ORDER BY id DESC", (qid[k],)).fetchall():
        admin.post(BASE + f"/taqsimot/{t_id}/delete", allow_redirects=False)
    admin.post(BASE + f"/qurilmalar/{qid[k]}/delete", allow_redirects=False)
check("9a. Qurilmalar o'chirildi", all(one("SELECT 1 FROM qurilmalar WHERE id=?", qid[k]) is None for k in qid))
check("9b. Hisobotda qurilma nusxasi qoldi, havola uzildi",
      [(x[0], x[6]) for x in rows_of(INV2)] == [(inv_no[1], None)], rows_of(INV2))
check("9c. Hisobot sahifasi ochiladi", admin.get(BASE + f"/inventarizatsiya/{INV2}").status_code == 200)
for i in (INV, INV2):
    admin.post(BASE + f"/inventarizatsiya/{i}/delete", allow_redirects=False)
for k in xid:
    admin.post(BASE + f"/xodimlar/{xid[k]}/delete", allow_redirects=False)
for _n, (_l, uid) in users.items():
    admin.post(BASE + f"/admin/users/{uid}/delete", allow_redirects=False)
check("Tozalash", one("SELECT COUNT(*) FROM inventarizatsiyalar WHERE id IN (?, ?)", INV, INV2)[0] == 0
      and all(one("SELECT 1 FROM xodimlar WHERE id=?", xid[k]) is None for k in xid))

print(f"\n{sum(results)}/{len(results)} PASS")
sys.exit(0 if all(results) else 1)
