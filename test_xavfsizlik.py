"""Xavfsizlik testlari: CSRF himoyasi, parol siyosati va muddati, majburiy almashtirish,
ikki bosqichli kirish (TOTP + zaxira kodlar), sessiyalarni bekor qilish.

Ishlab turgan serverga so'rov yuboradi (BASE). Server bilan bir xil DATA_DIR / DATABASE_URL bilan
ishga tushiring (ba'zi natijalar bazadan tekshiriladi). Faqat sinov nusxasida ishga tushiring.
"""
import base64
import hashlib
import hmac
import html
import json
import re
import struct
import sys
import time
from datetime import datetime, timedelta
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


def run_sql(sql, *args):
    con = testdb.connect()
    try:
        con.execute(sql, args)
        con.commit()
    finally:
        con.close()


# ---------- TOTP (RFC 6238) — server kodidan mustaqil ----------
def totp(secret, step):
    s = secret.replace(" ", "").upper()
    key = base64.b32decode(s + "=" * (-len(s) % 8))
    d = hmac.new(key, struct.pack(">Q", step), hashlib.sha1).digest()
    o = d[-1] & 15
    return str((struct.unpack(">I", d[o:o + 4])[0] & 0x7FFFFFFF) % 10**6).zfill(6)


def now_step():
    return int(time.time() // 30)


def fresh_code(secret, login_):
    """Hali ishlatilmagan kod: oxirgi qabul qilingan qadamdan keyingisi."""
    last = one("SELECT totp_oxirgi FROM users WHERE login=?", login_)[0]
    while True:
        step = now_step() if last is None else max(now_step(), last + 1)
        if step <= now_step() + 1:  # server ±1 qadamni qabul qiladi
            return totp(secret, step)
        time.sleep(1)


def login(user, password):
    s = requests.Session()
    r = s.post(BASE + "/login", data={"login": user, "password": password}, allow_redirects=False)
    return s, r


def sec(admin_s, **kw):
    """Xavfsizlik sozlamalari (berilmaganlari — standart)."""
    data = {"parol_min_uzunlik": "8", "parol_harf_raqam": "1", "parol_muddat_kun": "0", "ikki_bosqich": ""}
    data.update(kw)
    data = {k: v for k, v in data.items() if v}  # None / "" — belgi o'chiq
    return admin_s.post(BASE + "/admin/sozlamalar/xavfsizlik", data=data, allow_redirects=False)


def create_user(admin_s, login_, password, must_change=False):
    data = {"login": login_, "password": password, "role": "user", "full_name": "Xavfsizlik Test"}
    if must_change:
        data["parol_almashtirish"] = "1"
    return admin_s.post(BASE + "/admin/users/create", data=data, allow_redirects=False)


def uid(login_):
    r = one("SELECT id FROM users WHERE login=?", login_)
    return r[0] if r else None


run = int(time.time() * 1000) % 10**7
U1, U2, U3 = f"xa{run}", f"xb{run}", f"xc{run}"
P1 = "Kuchli2024x"

admin, r = login("admin", "admin")
check("Admin login", r.status_code == 302)
sec(admin)

# ===================== 1. CSRF =====================
page = admin.get(BASE + "/admin/sozlamalar").text
m = re.search(r'<meta name="csrf-token" content="([0-9a-f]{40})">', page)
check("1a. Sahifada CSRF token bor", m is not None and "_csrf" in page)
TOK = m.group(1) if m else ""
r = csrf_helper.raw_request(admin, "POST", BASE + "/admin/sozlamalar", data={"org_nomi": "X"}, allow_redirects=False)
check("1b. Tokensiz POST rad etiladi", r.status_code == 403 and "Xavfsizlik tekshiruvidan" in r.text, r.status_code)
r = csrf_helper.raw_request(admin, "POST", BASE + "/admin/sozlamalar", data={"org_nomi": "X", "_csrf": "0" * 40},
                            allow_redirects=False)
check("1c. Noto'g'ri token rad etiladi", r.status_code == 403)
r = csrf_helper.raw_request(admin, "POST", BASE + "/admin/sozlamalar", data={"org_nomi": "", "_csrf": TOK},
                            allow_redirects=False)
check("1d. Formadagi to'g'ri token qabul qilinadi", r.status_code == 302 and "saqlandi" in loc(r), loc(r))
r = csrf_helper.raw_request(admin, "POST", BASE + "/admin/sozlamalar", data={"org_nomi": "", "_csrf": TOK},
                            headers={"Origin": "http://evil.example"}, allow_redirects=False)
check("1e. Boshqa saytdan (Origin) — token bilan ham rad", r.status_code == 403)
r = csrf_helper.raw_request(admin, "POST", BASE + "/admin/sozlamalar", data={"org_nomi": "", "_csrf": TOK},
                            headers={"Referer": "http://evil.example/page"}, allow_redirects=False)
check("1f. Boshqa saytdan (Referer) — rad", r.status_code == 403)
r = csrf_helper.raw_request(admin, "POST", BASE + "/admin/sozlamalar", data={"org_nomi": "", "_csrf": TOK},
                            headers={"Origin": BASE}, allow_redirects=False)
check("1g. Shu saytdan (Origin) — qabul", r.status_code == 302)
r = requests.post(BASE + "/login", data={"login": "admin", "password": "admin"},
                  headers={"Origin": "http://evil.example"}, allow_redirects=False)
check("1h. Boshqa saytdan login formasi rad etiladi", r.status_code == 403)
upload = csrf_helper.raw_request(admin, "POST", BASE + "/admin/zaxira/upload",
                                 files={"fayl": ("x.json.gz", b"x")}, data={"tasdiq": "1"}, allow_redirects=False)
check("1i. Fayl yuklash (multipart) ham tokensiz rad", upload.status_code == 403)

# ===================== 2. Parol siyosati =====================
for pw, why, needle in (("Ab1", "qisqa", "kamida 8"), ("abcdefghij", "raqamsiz", "harf ham, raqam"),
                        (f"{U1}123", "login bor", "login"), ("password1", "oddiy", "oddiy")):
    r = create_user(admin, U1, pw)
    check(f"2a. Parol rad etildi: {why}", "kind=error" in loc(r) and needle in loc(r).lower(), loc(r))
check("2b. Rad etilgan foydalanuvchi yaratilmadi", uid(U1) is None)
r = create_user(admin, U1, P1, must_change=True)
check("2c. Talabga mos parol bilan yaratildi", "kind=error" not in loc(r) and uid(U1) is not None, loc(r))
row = one("SELECT parol_almashtirish, parol_ozgargan FROM users WHERE login=?", U1)
check("2d. Keyingi kirishda almashtirish belgilandi, sana bor", bool(row[0]) and row[1] is not None, str(row))

u1, r = login(U1, P1)
check("2e. Kirdi", r.status_code == 302)
r = u1.get(BASE + "/dashboard", allow_redirects=False)
check("2f. Boshqa sahifa o'rniga profil (parol almashtirish)", loc(r) == "/profil?majburiy=parol", loc(r))
r = u1.get(BASE + "/profil?majburiy=parol")
check("2g. Profilda talab va eslatma ko'rinadi", "Kamida 8 belgi" in r.text and "Administrator parolingizni" in r.text)
other, _ = login(U1, P1)  # boshqa qurilmadagi sessiya
r = u1.post(BASE + "/profil/parol", data={"joriy": "xato", "yangi": "Yangi2024z", "tasdiq": "Yangi2024z"}, allow_redirects=False)
check("2h. Joriy parol noto'g'ri", "kind=error" in loc(r) and "noto'g'ri" in loc(r), loc(r))
r = u1.post(BASE + "/profil/parol", data={"joriy": P1, "yangi": "Yangi2024z", "tasdiq": "Yangi2024y"}, allow_redirects=False)
check("2i. Tasdiq mos emas", "bir xil emas" in loc(r), loc(r))
r = u1.post(BASE + "/profil/parol", data={"joriy": P1, "yangi": P1, "tasdiq": P1}, allow_redirects=False)
check("2j. Eski parolni qayta qo'yib bo'lmaydi", "farq qilishi" in loc(r), loc(r))
r = u1.post(BASE + "/profil/parol", data={"joriy": P1, "yangi": "12345678", "tasdiq": "12345678"}, allow_redirects=False)
check("2k. Yangi parol ham siyosatga tekshiriladi", "kind=error" in loc(r), loc(r))
P1b = "Yangi2024z"
r = u1.post(BASE + "/profil/parol", data={"joriy": P1, "yangi": P1b, "tasdiq": P1b}, allow_redirects=False)
check("2l. Parol almashtirildi", r.status_code == 302 and "almashtirildi" in loc(r), loc(r))
r = u1.get(BASE + "/dashboard", allow_redirects=False)
check("2m. Endi profilga yo'naltirmaydi, shu brauzer tizimda", "/profil" not in loc(r) and "/login" not in loc(r),
      f"{r.status_code} {loc(r)}")
r = other.get(BASE + "/profil", allow_redirects=False)
check("2n. Boshqa qurilmadagi sessiya yopildi", r.status_code == 302 and "/login" in loc(r), loc(r))
check("2o. Belgi olib tashlandi", not one("SELECT parol_almashtirish FROM users WHERE login=?", U1)[0])

# Murakkabroq talablar
r = sec(admin, parol_min_uzunlik="10", parol_katta_kichik="1", parol_belgi="1")
check("2p. Talablar saqlandi", "saqlandi" in loc(r), loc(r))
r = u1.post(BASE + "/profil/parol", data={"joriy": P1b, "yangi": "yangi2024zz", "tasdiq": "yangi2024zz"}, allow_redirects=False)
check("2q. Katta harfsiz rad", "katta va kichik" in loc(r), loc(r))
r = u1.post(BASE + "/profil/parol", data={"joriy": P1b, "yangi": "Yangi2024zz", "tasdiq": "Yangi2024zz"}, allow_redirects=False)
check("2r. Maxsus belgisiz rad", "maxsus belgi" in loc(r), loc(r))
r = u1.get(BASE + "/profil")
check("2s. Profilda yangi talab matni", "Kamida 10 belgi" in r.text and "maxsus belgi" in r.text)
P1c = "Yangi-2024zz"
r = u1.post(BASE + "/profil/parol", data={"joriy": P1b, "yangi": P1c, "tasdiq": P1c}, allow_redirects=False)
check("2t. Barcha talablarga mos parol qabul qilindi", "almashtirildi" in loc(r), loc(r))
u1.cookies.update(r.cookies)

# Parol muddati
sec(admin, parol_muddat_kun="30")
r = u1.get(BASE + "/dashboard", allow_redirects=False)
check("2u. Muddat ichida — yo'naltirilmaydi", "/profil" not in loc(r), loc(r))
old = (datetime.now() - timedelta(days=45)).strftime("%Y-%m-%d %H:%M:%S")
run_sql("UPDATE users SET parol_ozgargan=? WHERE login=?", old, U1)
r = u1.get(BASE + "/dashboard", allow_redirects=False)
check("2v. Muddat o'tgach — parolni almashtirish talab qilinadi", loc(r) == "/profil?majburiy=parol", loc(r))
check("2w. Eslatmada muddat tugagani yoziladi", "muddati tugagan" in u1.get(BASE + "/profil?majburiy=parol").text)
sec(admin)
r = u1.get(BASE + "/dashboard", allow_redirects=False)
check("2x. Muddat o'chirilgach — yana ishlaydi", "/profil" not in loc(r), loc(r))

# Talabga mos bo'lmagan eski parol
sec(admin, parol_min_uzunlik="4", parol_harf_raqam=None)
create_user(admin, U3, "zaifp")
check("2y. Yumshoq siyosatda oddiy parol bilan yaratildi", uid(U3) is not None)
sec(admin, parol_kuchsiz_almashtir="1")
u3, r = login(U3, "zaifp")
r = u3.get(BASE + "/dashboard", allow_redirects=False)
check("2z. Talabga mos bo'lmagan parol bilan kirgach — almashtirish talab qilinadi",
      loc(r) == "/profil?majburiy=parol", loc(r))
sec(admin)

# ===================== 3. Ikki bosqichli kirish =====================
r = u1.get(BASE + "/profil/2fa")
sm = re.search(r'<code id="totp-secret">([A-Z2-7 ]+)</code>', r.text)
tm = re.search(r'name="token" value="([^"]+)"', r.text)
check("3a. Sozlash sahifasi: QR va kalit", r.status_code == 200 and "<svg" in r.text and sm and tm)
SECRET = sm.group(1).replace(" ", "") if sm else ""
TOKEN = html.unescape(tm.group(1)) if tm else ""
r = u1.post(BASE + "/profil/2fa", data={"token": TOKEN, "kod": "000000" if totp(SECRET, now_step()) != "000000" else "111111"},
            allow_redirects=False)
check("3b. Noto'g'ri kod bilan yoqilmaydi", r.status_code == 400 and one("SELECT totp_secret FROM users WHERE login=?", U1)[0] is None)
r = u1.post(BASE + "/profil/2fa", data={"token": "buzilgan", "kod": totp(SECRET, now_step())}, allow_redirects=False)
check("3c. Buzilgan token rad etiladi", "kind=error" in loc(r), loc(r))
r = u1.post(BASE + "/profil/2fa", data={"token": TOKEN, "kod": totp(SECRET, now_step())}, allow_redirects=False)
codes = re.findall(r"<li><code>([a-z0-9]{5}-[a-z0-9]{5})</code></li>", r.text)
check("3d. Yoqildi, 10 ta zaxira kod ko'rsatildi", r.status_code == 200 and len(codes) == 10, len(codes))
row = one("SELECT totp_secret, zaxira_kodlar FROM users WHERE login=?", U1)
check("3e. Kalit saqlandi, kodlar faqat xesh holida", row[0] == SECRET and codes and codes[0] not in (row[1] or ""))
aud = one("SELECT ozgarishlar FROM audit_jurnali WHERE obyekt='foydalanuvchi' AND nomi=? AND ozgarishlar LIKE ? ORDER BY id DESC",
          U1, "%ikki_bosqich_holat%")
check("3f. Auditda yoqilgani yozildi, kalitsiz", aud is not None and SECRET not in aud[0] and json.loads(aud[0])["ikki_bosqich_holat"] == [False, True],
      aud[0] if aud else "")
check("3g. Admin ro'yxatida 2FA belgisi", ">2FA</span>" in admin.get(BASE + "/admin").text)

u1.post(BASE + "/logout", allow_redirects=False)
s, r = login(U1, P1c)
check("3h. Paroldan so'ng ikkinchi bosqich so'raladi", r.status_code == 302 and loc(r) == "/login/2fa" and "it_hisobot_session" not in s.cookies,
      loc(r))
check("3i. Kod kiritilmaguncha tizimga kirmagan", "/login" in loc(s.get(BASE + "/dashboard", allow_redirects=False)))
r = s.get(BASE + "/login/2fa")
check("3j. Kod sahifasi", r.status_code == 200 and U1 in r.text and 'name="kod"' in r.text)
last = one("SELECT totp_oxirgi FROM users WHERE login=?", U1)[0]
r = s.post(BASE + "/login/2fa", data={"kod": totp(SECRET, last)}, allow_redirects=False)
check("3k. Ishlatilgan kodni qayta ishlatib bo'lmaydi", r.status_code == 401, r.status_code)
r = s.post(BASE + "/login/2fa", data={"kod": fresh_code(SECRET, U1)}, allow_redirects=False)
check("3l. To'g'ri kod bilan kirdi", r.status_code == 302 and "it_hisobot_session" in s.cookies, f"{r.status_code} {loc(r)}")
check("3m. Tizimda", s.get(BASE + "/profil").status_code == 200)
aud = one("SELECT ozgarishlar FROM audit_jurnali WHERE amal='kirish' AND nomi=? ORDER BY id DESC", U1)
check("3n. Auditda ikkinchi bosqich usuli", aud and '"ilova"' in (aud[0] or ""), aud)
r = requests.post(BASE + "/login/2fa", data={"kod": fresh_code(SECRET, U1)}, allow_redirects=False)
check("3o. Paroldan o'tmasdan kod sahifasi ishlamaydi", r.status_code == 302 and "/login" in loc(r) and "2fa" not in loc(r))

# Zaxira kod bilan kirish
s.post(BASE + "/logout", allow_redirects=False)
s, r = login(U1, P1c)
r = s.post(BASE + "/login/2fa", data={"kod": codes[0].upper()}, allow_redirects=False)
check("3p. Zaxira kod bilan kirdi", r.status_code == 302 and "it_hisobot_session" in s.cookies, r.status_code)
s.post(BASE + "/logout", allow_redirects=False)
s, r = login(U1, P1c)
r = s.post(BASE + "/login/2fa", data={"kod": codes[0]}, allow_redirects=False)
check("3q. Zaxira kod ikkinchi marta ishlamaydi", r.status_code == 401)
r = s.post(BASE + "/login/2fa", data={"kod": codes[1]}, allow_redirects=False)
check("3r. Boshqa zaxira kod ishlaydi", r.status_code == 302)
check("3s. Profilda qolgan kodlar soni", "Qolgan zaxira kodlar: 8 ta" in s.get(BASE + "/profil").text)
r = s.post(BASE + "/profil/2fa/kodlar", data={"kod": "123"}, allow_redirects=False)
check("3t. Kodsiz yangi zaxira kodlar berilmaydi", "kind=error" in loc(r))
r = s.post(BASE + "/profil/2fa/kodlar", data={"kod": fresh_code(SECRET, U1)}, allow_redirects=False)
codes2 = re.findall(r"<li><code>([a-z0-9]{5}-[a-z0-9]{5})</code></li>", r.text)
check("3u. Yangi zaxira kodlar", len(codes2) == 10 and not set(codes2) & set(codes))

# Majburiy rejim
create_user(admin, U2, P1)
sec(admin, ikki_bosqich="hamma")
u2, _ = login(U2, P1)
r = u2.get(BASE + "/dashboard", allow_redirects=False)
check("3v. Majburiy: 2FA'siz foydalanuvchi avval uni sozlaydi", loc(r) == "/profil?majburiy=2fa", loc(r))
check("3w. Admin ham (2FA yo'q)", admin.get(BASE + "/admin", allow_redirects=False).headers.get("Location") == "/profil?majburiy=2fa")
r = s.post(BASE + "/profil/2fa/ochirish", data={"kod": fresh_code(SECRET, U1)}, allow_redirects=False)
check("3x. Majburiy bo'lsa o'chirib bo'lmaydi", "majburiy" in loc(r) and one("SELECT totp_secret FROM users WHERE login=?", U1)[0])
# 2FA'siz admin "majburiy" rejimda sozlamalarni o'zgartira olmaydi (3aa) — rejim bazada almashtiriladi
run_sql("UPDATE sozlamalar SET qiymat='admin' WHERE kalit='ikki_bosqich'")
check("3y. 'Adminlar uchun' — oddiy foydalanuvchi erkin", "/profil" not in loc(u2.get(BASE + "/dashboard", allow_redirects=False)))
check("3z. 'Adminlar uchun' — admin sozlashi kerak", admin.get(BASE + "/admin", allow_redirects=False).headers.get("Location") == "/profil?majburiy=2fa")
r = admin.post(BASE + "/admin/sozlamalar/xavfsizlik", data={"parol_min_uzunlik": "8", "parol_harf_raqam": "1", "parol_muddat_kun": "0"},
               allow_redirects=False)
check("3aa. Majburiy 2FA'ni yoqmagan admin sozlamani ham o'zgartira olmaydi (avval 2FA)", loc(r) == "/profil?majburiy=2fa", loc(r))
run_sql("UPDATE sozlamalar SET qiymat='' WHERE kalit='ikki_bosqich'")
check("3ab. Sozlama tozalangach admin yana ishlaydi", admin.get(BASE + "/admin", allow_redirects=False).status_code == 200)

# Admin bekor qiladi (telefon yo'qolgan)
r = admin.post(BASE + f"/admin/users/{uid(U1)}/reset_2fa", allow_redirects=False)
check("3ac. Admin 2FA'ni bekor qildi", "bekor qilindi" in loc(r) and one("SELECT totp_secret FROM users WHERE login=?", U1)[0] is None, loc(r))
check("3ad. Foydalanuvchining ochiq sessiyasi yopildi", "/login" in loc(s.get(BASE + "/profil", allow_redirects=False)))
s, r = login(U1, P1c)
check("3ae. Endi faqat parol bilan kiradi", loc(r) != "/login/2fa" and "it_hisobot_session" in s.cookies, loc(r))

# Profildan o'chirish
r = s.get(BASE + "/profil/2fa")
SECRET2 = re.search(r'<code id="totp-secret">([A-Z2-7 ]+)</code>', r.text).group(1).replace(" ", "")
TOKEN2 = html.unescape(re.search(r'name="token" value="([^"]+)"', r.text).group(1))
s.post(BASE + "/profil/2fa", data={"token": TOKEN2, "kod": totp(SECRET2, now_step())}, allow_redirects=False)
check("3af. Qayta yoqildi", one("SELECT totp_secret FROM users WHERE login=?", U1)[0] == SECRET2)
r = s.post(BASE + "/profil/2fa/ochirish", data={"kod": "999999" if totp(SECRET2, now_step()) != "999999" else "888888"}, allow_redirects=False)
check("3ag. Noto'g'ri kod bilan o'chmaydi", "kind=error" in loc(r) and one("SELECT totp_secret FROM users WHERE login=?", U1)[0])
r = s.post(BASE + "/profil/2fa/ochirish", data={"kod": fresh_code(SECRET2, U1)}, allow_redirects=False)
check("3ah. To'g'ri kod bilan o'chirildi", "o'chirildi" in loc(r) and one("SELECT totp_secret, zaxira_kodlar FROM users WHERE login=?", U1) == (None, None), loc(r))

# ===================== 4. Sessiyalar =====================
s2, _ = login(U1, P1c)
r = s.post(BASE + "/profil/sessiyalar", allow_redirects=False)
s.cookies.update(r.cookies)
check("4a. Boshqa qurilmalar yopildi", "yopildi" in loc(r), loc(r))
check("4b. Joriy brauzer tizimda qoldi", s.get(BASE + "/profil", allow_redirects=False).status_code == 200)
check("4c. Boshqa sessiya yaroqsiz", "/login" in loc(s2.get(BASE + "/profil", allow_redirects=False)))
s3, _ = login(U1, P1c)
r = admin.post(BASE + f"/admin/users/{uid(U1)}/reset_password", data={"password": "Admin-2024q"}, allow_redirects=False)
check("4d. Admin parolni yangiladi", "yangilandi" in loc(r), loc(r))
check("4e. Foydalanuvchining sessiyalari yopildi", "/login" in loc(s3.get(BASE + "/profil", allow_redirects=False)))
r = admin.post(BASE + f"/admin/users/{uid(U1)}/reset_password", data={"password": "123"}, allow_redirects=False)
check("4f. Admin ham siyosatni chetlab o'ta olmaydi", "kind=error" in loc(r), loc(r))

# ===================== Tozalash =====================
sec(admin)
for u in (U1, U2, U3):
    if uid(u):
        admin.post(BASE + f"/admin/users/{uid(u)}/delete", allow_redirects=False)
check("Tozalash", all(uid(u) is None for u in (U1, U2, U3)))

print(f"\n{sum(results)}/{len(results)} PASS")
sys.exit(0 if all(results) else 1)
