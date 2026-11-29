"""Xavfsizlik: CSRF himoyasi, parol siyosati, ikki bosqichli kirish (TOTP) va zaxira kodlar.

Tashqi kutubxonasiz: TOTP — RFC 6238 (HMAC-SHA1, 30 soniya, 6 raqam), Google Authenticator,
Microsoft Authenticator, Aegis, 2FAS va boshqa ilovalar bilan ishlaydi.
"""
import base64
import hashlib
import hmac
import json
import os
import secrets
import struct
import time
from datetime import datetime, timedelta
from urllib.parse import quote, urlsplit

from . import auth

# ======================================================================
# CSRF
# ======================================================================
CSRF_FIELD = "_csrf"
CSRF_HEADER = "x-csrf-token"
_SAFE_METHODS = {"GET", "HEAD", "OPTIONS", "TRACE"}
# Qo'shimcha ishonchli manbalar (teskari proksi Host sarlavhasini o'zgartirsa): vergul bilan
# CSRF_TRUSTED_ORIGINS=https://it.example.local,https://10.0.0.5
_TRUSTED = {o.strip().rstrip("/").lower() for o in (os.environ.get("CSRF_TRUSTED_ORIGINS") or "").split(",") if o.strip()}


def csrf_token(session_cookie: str | None) -> str:
    """Sessiyaga bog'langan token (sessiya cookie'si va maxfiy kalitdan HMAC). Sessiya bo'lmasa — bo'sh."""
    if not session_cookie:
        return ""
    return hmac.new(auth.SECRET_KEY.encode(), b"csrf|" + session_cookie.encode(), hashlib.sha256).hexdigest()[:40]


def _host_of(url: str) -> str:
    try:
        return (urlsplit(url).netloc or "").lower()
    except ValueError:
        return ""


def same_origin(request, url: str) -> bool:
    """So'rov manbasi (Origin/Referer) shu saytmi: Host (yoki proksi bergan X-Forwarded-Host) bilan bir xil."""
    if not url or url == "null":
        return False
    if url.rstrip("/").lower() in _TRUSTED:
        return True
    host = _host_of(url)
    if not host:
        return False
    allowed = {(request.headers.get("host") or "").lower()}
    fwd = request.headers.get("x-forwarded-host")
    if fwd:
        allowed.update(h.strip().lower() for h in fwd.split(","))
    return host in allowed


async def csrf_failure(request) -> str | None:
    """Holatni o'zgartiruvchi so'rovni tekshiradi. Xato bo'lsa — sabab ("origin" | "token"), aks holda None.

    1) Origin (yo'q bo'lsa Referer) sarlavhasi bor bo'lsa — shu sayt bo'lishi shart. Brauzerlar boshqa
       saytdan yuborilgan formaga har doim Origin qo'yadi.
    2) Sessiya cookie'si bor bo'lsa — formadagi `_csrf` maydoni yoki `X-CSRF-Token` sarlavhasi sessiya
       tokeniga teng bo'lishi shart.
    """
    if request.method in _SAFE_METHODS:
        return None
    origin = request.headers.get("origin")
    if origin is not None:
        if not same_origin(request, origin):
            return "origin"
    else:
        referer = request.headers.get("referer")
        if referer and not same_origin(request, referer):
            return "origin"
    session_cookie = request.cookies.get(auth.SESSION_NAME)
    if not session_cookie:
        return None
    expected = csrf_token(session_cookie)
    sent = request.headers.get(CSRF_HEADER)
    if not sent:
        ctype = (request.headers.get("content-type") or "").lower()
        if ctype.startswith(("application/x-www-form-urlencoded", "multipart/form-data")):
            try:
                form = await request.form()  # Starlette natijani saqlab qo'yadi — endpoint qayta o'qimaydi
                sent = form.get(CSRF_FIELD)
            except Exception:  # noqa: BLE001
                sent = None
    if not sent or not isinstance(sent, str) or not hmac.compare_digest(sent, expected):
        return "token"
    return None


# ======================================================================
# Parol siyosati
# ======================================================================
_COMMON = {
    "password", "password1", "passw0rd", "12345678", "123456789", "1234567890", "11111111", "00000000",
    "qwerty123", "qwertyuiop", "1q2w3e4r", "1qaz2wsx", "admin123", "admin1234", "administrator",
    "parol123", "iloveyou", "abc12345", "abcd1234", "qwerty12", "q1w2e3r4", "88888888", "87654321",
}
MAX_PASSWORD = 128


def policy(cfg: dict) -> dict:
    def num(key, lo, hi, default):
        try:
            return max(lo, min(hi, int(cfg.get(key) or default)))
        except (TypeError, ValueError):
            return default
    return {
        "min": num("parol_min_uzunlik", 4, 64, 8),
        "harf_raqam": cfg.get("parol_harf_raqam") == "1",
        "katta_kichik": cfg.get("parol_katta_kichik") == "1",
        "belgi": cfg.get("parol_belgi") == "1",
        "muddat": num("parol_muddat_kun", 0, 3650, 0),
    }


def check_password(password: str, cfg: dict, login: str | None = None) -> list:
    """Siyosat buzilishlari: [(xabar_kaliti, args), ...]; bo'sh ro'yxat — parol mos."""
    p = policy(cfg)
    pw = password or ""
    errors = []
    if len(pw) < p["min"]:
        errors.append(("Parol kamida {0} belgidan iborat bo'lishi kerak", (p["min"],)))
    if len(pw) > MAX_PASSWORD:
        errors.append(("Parol {0} belgidan oshmasligi kerak", (MAX_PASSWORD,)))
    if p["harf_raqam"] and not (any(c.isalpha() for c in pw) and any(c.isdigit() for c in pw)):
        errors.append(("Parolda harf ham, raqam ham bo'lishi kerak", ()))
    if p["katta_kichik"] and not (any(c.isupper() for c in pw) and any(c.islower() for c in pw)):
        errors.append(("Parolda katta va kichik harflar bo'lishi kerak", ()))
    if p["belgi"] and not any(not c.isalnum() for c in pw):
        errors.append(("Parolda kamida bitta maxsus belgi bo'lishi kerak (masalan, ! @ # -)", ()))
    low = pw.lower()
    if login and len(login) >= 3 and login.lower() in low:
        errors.append(("Parolda login bo'lmasligi kerak", ()))
    if low in _COMMON or (len(set(pw)) <= 2 and len(pw) > 0):
        errors.append(("Bu parol juda oddiy — boshqasini tanlang", ()))
    return errors


def policy_hint(cfg: dict, translate) -> str:
    """Formalar ostidagi qisqa talab matni: "Kamida 8 belgi, harf va raqam"."""
    p = policy(cfg)
    parts = [translate("Kamida {0} belgi", p["min"])]
    if p["harf_raqam"]:
        parts.append(translate("harf va raqam"))
    if p["katta_kichik"]:
        parts.append(translate("katta va kichik harf"))
    if p["belgi"]:
        parts.append(translate("maxsus belgi"))
    return ", ".join(parts)


def password_expired(user, cfg: dict, now: datetime | None = None) -> bool:
    p = policy(cfg)
    if not p["muddat"] or user.auth_source == "ldap":
        return False
    changed = user.parol_ozgargan or user.created_at
    if changed is None:
        return False
    return (now or datetime.now()) - changed > timedelta(days=p["muddat"])


def must_change_password(user, cfg: dict) -> bool:
    if user.auth_source == "ldap":
        return False
    return bool(user.parol_almashtirish) or password_expired(user, cfg)


# ======================================================================
# Ikki bosqichli kirish (TOTP, RFC 6238)
# ======================================================================
TOTP_STEP = 30
TOTP_DIGITS = 6
RECOVERY_COUNT = 10


def new_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode().rstrip("=")


def _key(secret: str) -> bytes:
    s = secret.strip().replace(" ", "").upper()
    return base64.b32decode(s + "=" * (-len(s) % 8))


def totp(secret: str, step: int) -> str:
    digest = hmac.new(_key(secret), struct.pack(">Q", step), hashlib.sha1).digest()
    off = digest[-1] & 0x0F
    code = (struct.unpack(">I", digest[off:off + 4])[0] & 0x7FFFFFFF) % (10 ** TOTP_DIGITS)
    return str(code).zfill(TOTP_DIGITS)


def current_step(now: float | None = None) -> int:
    return int((now if now is not None else time.time()) // TOTP_STEP)


def verify_totp(secret: str, code: str, last_step: int | None = None, now: float | None = None) -> int | None:
    """Kod to'g'ri bo'lsa — uning vaqt qadami (keyingi safar shu va undan oldingi qadamlar qabul qilinmaydi:
    bir kodni ikki marta ishlatib bo'lmaydi). Telefon soati ±30 soniya farq qilsa ham qabul qilinadi."""
    code = "".join(ch for ch in (code or "") if ch.isdigit())
    if len(code) != TOTP_DIGITS or not secret:
        return None
    base = current_step(now)
    for step in (base, base - 1, base + 1):
        if last_step is not None and step <= last_step:
            continue
        if hmac.compare_digest(totp(secret, step), code):
            return step
    return None


def otpauth_uri(secret: str, login: str, issuer: str) -> str:
    label = quote(f"{issuer}:{login}", safe="")
    return f"otpauth://totp/{label}?secret={secret}&issuer={quote(issuer, safe='')}&digits={TOTP_DIGITS}&period={TOTP_STEP}"


def format_secret(secret: str) -> str:
    return " ".join(secret[i:i + 4] for i in range(0, len(secret), 4))


# ---------- Zaxira (tiklash) kodlari ----------
def _code_hash(code: str) -> str:
    norm = "".join(ch for ch in code.lower() if ch.isalnum())
    return hashlib.sha256(("itq-recovery|" + norm).encode()).hexdigest()


def new_recovery_codes() -> tuple[list, str]:
    """(ko'rsatiladigan kodlar, bazaga saqlanadigan JSON xeshlar)."""
    alphabet = "abcdefghjkmnpqrstuvwxyz23456789"
    codes = []
    for _ in range(RECOVERY_COUNT):
        raw = "".join(secrets.choice(alphabet) for _ in range(10))
        codes.append(f"{raw[:5]}-{raw[5:]}")
    return codes, json.dumps([_code_hash(c) for c in codes])


def recovery_count(stored: str | None) -> int:
    try:
        return len(json.loads(stored or "[]"))
    except ValueError:
        return 0


def use_recovery_code(stored: str | None, code: str) -> str | None:
    """Kod to'g'ri bo'lsa — uni olib tashlangan yangi JSON, aks holda None."""
    try:
        hashes = json.loads(stored or "[]")
    except ValueError:
        return None
    h = _code_hash(code or "")
    for i, x in enumerate(hashes):
        if hmac.compare_digest(x, h):
            return json.dumps(hashes[:i] + hashes[i + 1:])
    return None


def two_factor_required(user, cfg: dict) -> bool:
    mode = cfg.get("ikki_bosqich") or ""
    return mode == "hamma" or (mode == "admin" and user.role == "admin")
