"""Testlar uchun: requests sessiyasi brauzer kabi ishlashi — POST so'rovlarga CSRF tokeni qo'shiladi.

Brauzerda token sahifadagi <meta name="csrf-token"> dan JS orqali har bir formaga qo'yiladi. Testlarda
`import csrf_helper` qilinsa, sessiya cookie'si bor har bir POST/PUT/DELETE so'roviga shu token
`X-CSRF-Token` sarlavhasi bilan avtomatik qo'shiladi (token sahifadan o'qiladi, cookie bo'yicha keshlanadi).
"""
import re

import requests

SESSION_COOKIE = "it_hisobot_session"
_META = re.compile(r'<meta name="csrf-token" content="([^"]*)"')
_orig_request = requests.Session.request


def raw_request(session, method, url, **kwargs):
    """Tokensiz so'rov (CSRF himoyasini tekshirish uchun)."""
    return _orig_request(session, method, url, **kwargs)


def token_for(session, base: str, **kwargs) -> str:
    try:
        cookie = session.cookies.get(SESSION_COOKIE)
    except requests.cookies.CookieConflictError:
        cookie = next((c.value for c in session.cookies if c.name == SESSION_COOKIE), None)
    if not cookie:
        return ""
    cache = session.__dict__.setdefault("_csrf_cache", {})
    if cookie not in cache:
        tok = ""
        for path in ("/profil", "/login"):
            r = _orig_request(session, "GET", base + path, allow_redirects=False, **kwargs)
            m = _META.search(r.text or "")
            if m and m.group(1):
                tok = m.group(1)
                break
        cache[cookie] = tok
    return cache[cookie]


def _request(self, method, url, *args, **kwargs):
    if method.upper() not in ("GET", "HEAD", "OPTIONS"):
        m = re.match(r"https?://[^/]+", url)
        if m:
            extra = {k: kwargs[k] for k in ("verify", "timeout") if k in kwargs}
            tok = token_for(self, m.group(0), **extra)
            if tok:
                headers = dict(kwargs.get("headers") or {})
                headers.setdefault("X-CSRF-Token", tok)
                kwargs["headers"] = headers
    return _orig_request(self, method, url, *args, **kwargs)


requests.Session.request = _request
