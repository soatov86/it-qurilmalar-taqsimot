import hashlib
import os
import secrets
import time
from collections import defaultdict
from datetime import timedelta

from fastapi import Request
from itsdangerous import URLSafeTimedSerializer

# Session secret'ni restart'da o'zgarmasligi uchun faylda saqlaymiz.
# Birinchi ishga tushirishda yaratiladi, keyingi marotibalar o'qiladi.
# Shunda server qayta ishga tushganda ham foydalanuvchilar login'da qoladi.
_SECRET_FILE = os.path.join(
    # DATA_DIR (Docker'da /data) — konteyner qayta yaratilganda ham sessiyalar saqlanadi
    os.environ.get("DATA_DIR") or os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    ".it_hisobot_secret",
)


def _load_or_create_secret() -> str:
    """Session secret'ni fayldan o'qiydi; yo'q bo'lsa yaratib saqlaydi.

    Faylni yaza olmasak (masalan, read-only), xotirada saqlanadi —
    tizim ishlayveradi, lekin restart'da sessionlar yo'qoladi (eski xatti-harakat).
    """
    try:
        with open(_SECRET_FILE, "r", encoding="utf-8") as f:
            secret = f.read().strip()
        if secret:
            return secret
    except FileNotFoundError:
        pass
    except OSError:
        pass
    secret = secrets.token_hex(32)
    try:
        with open(_SECRET_FILE, "w", encoding="utf-8") as f:
            f.write(secret)
        # Faqat egasi o'qiy oladi (Unix); Windows'da bu qadam ta'sirsiz
        try:
            os.chmod(_SECRET_FILE, 0o600)
        except (OSError, NotImplementedError):
            pass
    except OSError:
        pass
    return secret


SECRET_KEY = _load_or_create_secret()


def rotate_secret() -> None:
    """Yangi sessiya kaliti — barcha ochiq sessiyalar bekor bo'ladi (masalan, baza zaxiradan tiklanganda:
    foydalanuvchi ID lari o'zgargan bo'lishi mumkin)."""
    global SECRET_KEY
    SECRET_KEY = secrets.token_hex(32)
    try:
        with open(_SECRET_FILE, "w", encoding="utf-8") as f:
            f.write(SECRET_KEY)
    except OSError:
        pass
SESSION_NAME = "it_hisobot_session"
SESSION_MAX_AGE = 8 * 60 * 60  # 8 soat


# ---------- Login rate limiting (brute-force himoyasi) ----------
# Har bir IP uchun muvaffaqiyatsiz login urinishlari slayding oyna (sliding
# window) usulida sanaladi. Oyna ichida chekka yetib borilsa, login vaqtincha
# blokkanadi. Xotirada saqlanadi (server restart'da tozalanadi — mahalliy
# tizim uchun yetarli).
LOGIN_MAX_ATTEMPTS = 5      # oyna ichida eng ko'p muvaffaqiyatsiz urinish
LOGIN_WINDOW = 15 * 60      # oyna uzunligi (soniya) — 15 daqiqa
_failed_logins: dict[str, list[float]] = defaultdict(list)


def login_rate_limited(ip: str) -> bool:
    """IP uchun rate limit qo'llanilganligini tekshiradi (slayding oyna)."""
    now = time.time()
    attempts = [t for t in _failed_logins.get(ip, []) if now - t < LOGIN_WINDOW]
    _failed_logins[ip] = attempts
    return len(attempts) >= LOGIN_MAX_ATTEMPTS


def record_failed_login(ip: str) -> None:
    """Muvaffaqiyatsiz login urinishini yozib oladi."""
    _failed_logins[ip].append(time.time())


def reset_failed_logins(ip: str) -> None:
    """Muvaffaqiyatli loginda hisoblagichni tozalaydi."""
    _failed_logins.pop(ip, None)


# scrypt parametrlari (parol KDF) — tez hash (SHA-256) o'rniga sekin KDF
_SCRYPT_N = 2 ** 14
_SCRYPT_R = 8
_SCRYPT_P = 1
_SCRYPT_DKLEN = 32


def _scrypt(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(
        password.encode("utf-8"), salt=salt,
        n=_SCRYPT_N, r=_SCRYPT_R, p=_SCRYPT_P, dklen=_SCRYPT_DKLEN,
    )


def hash_password(password: str) -> str:
    """Parolni scrypt KDF bilan hash qiladi. Format: scrypt$<salt>$<hash>."""
    salt = secrets.token_bytes(16)
    h = _scrypt(password, salt)
    return f"scrypt${salt.hex()}${h.hex()}"


def verify_password(password: str, password_hash: str) -> bool:
    """Parolni tekshiradi. Yangi (scrypt) va eski (SHA-256) formatlarni qo'llaydi.

    Taqqoslash constant-time (secrets.compare_digest) bilan bajariladi.
    """
    try:
        parts = password_hash.split("$")
        if parts[0] == "scrypt":
            # Yangi format: scrypt$<salt>$<hash>
            salt = bytes.fromhex(parts[1])
            stored = parts[2]
            h = _scrypt(password, salt).hex()
            return secrets.compare_digest(h, stored)
        # Eski format: <salt>$<sha256hash>
        salt, stored = password_hash.split("$", 1)
        h = hashlib.sha256((salt + password).encode("utf-8")).hexdigest()
        return secrets.compare_digest(h, stored)
    except Exception:
        return False


def needs_rehash(password_hash: str) -> bool:
    """Eski (SHA-256) formatdagi hash'ni aniqlash — login'da qayta hash qilish uchun."""
    return not password_hash.startswith("scrypt$")


def _serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(SECRET_KEY)


def create_session(request: Request, user_id: int, version: int = 0) -> None:
    """Foydalanuvchi uchun session cookie yaratadi.

    `version` — foydalanuvchining sessiya versiyasi: parol almashtirilganda yoki admin ikki bosqichli
    kirishni bekor qilganda oshiriladi va eski cookie'lar darhol yaroqsiz bo'ladi.
    """
    payload = _serializer().dumps({"user_id": user_id, "v": int(version or 0)})
    request.response.set_cookie(
        SESSION_NAME,
        payload,
        max_age=SESSION_MAX_AGE,
        httponly=True,
        samesite="lax",
        # HTTPS'da cookie faqat shifrlangan ulanish orqali yuboriladi
        # (teskari proksi orqasida X-Forwarded-Proto hisobga olinadi — run.py proxy_headers)
        secure=request.url.scheme == "https",
    )


def get_session(request: Request) -> tuple[int, int] | None:
    """(user_id, sessiya versiyasi) yoki None."""
    token = request.cookies.get(SESSION_NAME)
    if not token:
        return None
    try:
        data = _serializer().loads(token, max_age=SESSION_MAX_AGE)
        uid = data.get("user_id")
        return (int(uid), int(data.get("v") or 0)) if uid is not None else None
    except Exception:
        return None


def get_current_user_id(request: Request) -> int | None:
    """Cookie dan foydalanuvchi ID sini olish (muvaffaqiyatsiz bo'lsa None)."""
    s = get_session(request)
    return s[0] if s else None


# ---------- Ikki bosqichli kirish: parol to'g'ri, kod kutilmoqda ----------
PENDING_NAME = "it_hisobot_2fa"
PENDING_MAX_AGE = 5 * 60  # kodni kiritish uchun 5 daqiqa


def _pending_serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(SECRET_KEY, salt="ikki-bosqich")


def set_pending(response, request: Request, user_id: int, version: int, next_url: str | None) -> None:
    payload = _pending_serializer().dumps({"user_id": user_id, "v": int(version or 0), "next": next_url or ""})
    response.set_cookie(PENDING_NAME, payload, max_age=PENDING_MAX_AGE, httponly=True, samesite="strict",
                        secure=request.url.scheme == "https", path="/login")


def get_pending(request: Request) -> dict | None:
    token = request.cookies.get(PENDING_NAME)
    if not token:
        return None
    try:
        return _pending_serializer().loads(token, max_age=PENDING_MAX_AGE)
    except Exception:
        return None


def clear_pending(response) -> None:
    response.delete_cookie(PENDING_NAME, path="/login")


def setup_serializer() -> URLSafeTimedSerializer:
    """Ikki bosqichli kirishni sozlash paytida yangi kalit formada imzolangan holda yuriladi (15 daqiqa)."""
    return URLSafeTimedSerializer(SECRET_KEY, salt="ikki-bosqich-sozlash")


def clear_session(request: Request) -> None:
    request.response.delete_cookie(SESSION_NAME)


def require_login(request: Request):
    """Route himoyasi: login qilinmagan bo'lsa 401 qaytaradi."""
    user_id = get_current_user_id(request)
    if user_id is None:
        from fastapi import HTTPException

        raise HTTPException(status_code=401, detail="Avval tizimga kiring")
    return user_id
