"""Active Directory / LDAP orqali kirish.

Ikki rejim:
  ad   — Active Directory: foydalanuvchi o'z hisobi bilan to'g'ridan-to'g'ri bog'lanadi
         (login@domen yoki DOMEN\\login), so'ng o'z yozuvini qidiradi.
  ldap — boshqa LDAP (OpenLDAP, FreeIPA ...): xizmat hisobi (yoki anonim) bilan
         foydalanuvchi DN topiladi, so'ng shu DN va parol bilan bog'lanib tekshiriladi.

Natija: muvaffaqiyatli bo'lsa {"login", "full_name", "telefon"}; login/parol noto'g'ri
yoki guruhga a'zo bo'lmasa None; server/sozlama muammosida LdapError.
"""
import logging
import ssl
from urllib.parse import urlparse

log = logging.getLogger("it_hisobot.ldap")

TIMEOUT = 5  # soniya


class LdapError(Exception):
    """Ulanish yoki sozlama xatosi (xabar — tarjima kaliti, args — {0}, {1} uchun)."""

    def __init__(self, key: str, *args):
        super().__init__(key)
        self.key = key
        self.args_ = args


def enabled(cfg: dict) -> bool:
    return cfg.get("ldap_yoqilgan") == "1" and bool((cfg.get("ldap_server") or "").strip())


def normalize_login(login: str) -> str:
    """DOMEN\\ivanov, ivanov@example.local -> ivanov (kichik harflarda)."""
    s = (login or "").strip()
    if "\\" in s:
        s = s.split("\\", 1)[1]
    if "@" in s:
        s = s.split("@", 1)[0]
    return s.lower()


def _domain_to_dn(domain: str) -> str:
    parts = [p for p in (domain or "").strip().split(".") if p]
    return ",".join(f"DC={p}" for p in parts) if len(parts) > 1 else ""


def _servers(cfg: dict):
    from ldap3 import Server, ServerPool, FIRST, Tls

    verify = cfg.get("ldap_sert_tekshir", "1") == "1"
    tls = Tls(validate=ssl.CERT_REQUIRED if verify else ssl.CERT_NONE)
    servers = []
    for raw in (cfg.get("ldap_server") or "").split(","):
        raw = raw.strip()
        if not raw:
            continue
        if "://" not in raw:
            raw = "ldap://" + raw
        u = urlparse(raw)
        if u.scheme not in ("ldap", "ldaps") or not u.hostname:
            raise LdapError("LDAP server manzili noto'g'ri: {0}", raw)
        use_ssl = u.scheme == "ldaps"
        servers.append(Server(u.hostname, port=u.port or (636 if use_ssl else 389), use_ssl=use_ssl,
                              tls=tls, get_info=None, connect_timeout=TIMEOUT))
    if not servers:
        raise LdapError("LDAP server manzili kiritilmagan")
    return servers[0] if len(servers) == 1 else ServerPool(servers, FIRST, active=1, exhaust=True)


def _connection(cfg: dict, server, user=None, password=None):
    from ldap3 import Connection, SIMPLE, ANONYMOUS

    conn = Connection(server, user=user, password=password,
                      authentication=SIMPLE if user else ANONYMOUS,
                      receive_timeout=TIMEOUT, raise_exceptions=False, read_only=True)
    try:
        conn.open()
        if cfg.get("ldap_starttls") == "1" and not getattr(conn.server, "ssl", False):
            if not conn.start_tls():
                raise LdapError("StartTLS ishlamadi: {0}", conn.result.get("description", ""))
    except LdapError:
        raise
    except Exception as e:  # ulanib bo'lmadi, sertifikat xatosi va h.k.
        raise LdapError("LDAP serverga ulanib bo'lmadi: {0}", _short(e))
    return conn


def _short(e) -> str:
    return (str(e) or e.__class__.__name__).splitlines()[0][:200]


def _first(entry, *names) -> str:
    for n in names:
        if n in entry["attributes"]:
            v = entry["attributes"][n]
            if isinstance(v, list):
                v = v[0] if v else ""
            if v:
                return str(v)
    return ""


def _search_one(conn, base: str, flt: str, attrs):
    from ldap3 import SUBTREE

    ok = conn.search(base, flt, search_scope=SUBTREE, attributes=attrs, size_limit=2)
    entries = [e for e in conn.response or [] if e.get("type") == "searchResEntry"]
    if not ok and not entries:
        desc = conn.result.get("description", "")
        if desc not in ("success", "noSuchObject", ""):
            raise LdapError("LDAP qidiruv xatosi: {0}", desc)
    return entries


def _user_filter(cfg: dict, login_esc: str) -> str:
    custom = (cfg.get("ldap_filtr") or "").strip()
    if custom:
        if "{login}" not in custom:
            raise LdapError("Foydalanuvchi filtrida {login} bo'lishi kerak")
        return custom.replace("{login}", login_esc)
    if cfg.get("ldap_rejim", "ad") == "ad":
        return f"(&(objectClass=user)(sAMAccountName={login_esc}))"
    return f"(uid={login_esc})"


_ATTRS = ["displayName", "cn", "name", "telephoneNumber", "mobile", "sAMAccountName", "uid"]


def authenticate(cfg: dict, login: str, password: str):
    """Login/parolni AD/LDAP'da tekshiradi (yuqoridagi tavsifga qarang)."""
    from ldap3.utils.conv import escape_filter_chars

    sam = normalize_login(login)
    # Bo'sh parol bilan "anonim bog'lanish" muvaffaqiyatli bo'lib ketmasligi uchun
    if not sam or not password:
        return None
    if len(sam) > 100 or any(c in sam for c in "\x00\r\n"):
        return None
    login_esc = escape_filter_chars(sam)
    server = _servers(cfg)
    rejim = cfg.get("ldap_rejim", "ad")
    base = (cfg.get("ldap_base_dn") or "").strip()

    if rejim == "ad":
        domen = (cfg.get("ldap_domen") or "").strip()
        if not domen:
            raise LdapError("AD domeni kiritilmagan")
        base = base or _domain_to_dn(domen)
        bind_user = f"{sam}@{domen}" if "." in domen else f"{domen}\\{sam}"
        conn = _connection(cfg, server, bind_user, password)
        try:
            if not conn.bind():
                log.info("AD bind rad etildi: %s (%s)", bind_user, conn.result.get("description"))
                return None
            if not base:
                raise LdapError("Qidiruv bazasi (Base DN) kiritilmagan")
            entries = _search_one(conn, base, _user_filter(cfg, login_esc), _ATTRS)
            if len(entries) != 1:
                log.info("AD: foydalanuvchi yozuvi topilmadi: %s", sam)
                return None
            entry = entries[0]
            group = (cfg.get("ldap_guruh") or "").strip()
            if group:
                # 1.2.840.113556.1.4.1941 — ichma-ich guruhlarni ham hisobga oladi (AD)
                g = escape_filter_chars(group)
                flt = f"(&(distinguishedName={escape_filter_chars(entry['dn'])})(memberOf:1.2.840.113556.1.4.1941:={g}))"
                if not _search_one(conn, base, flt, ["distinguishedName"]):
                    log.info("AD: %s guruhga a'zo emas", sam)
                    return None
            return _result(sam, entry)
        finally:
            conn.unbind()

    # ---- Oddiy LDAP: qidirish, so'ng foydalanuvchi DN bilan bog'lanish ----
    if not base:
        raise LdapError("Qidiruv bazasi (Base DN) kiritilmagan")
    bind_dn = (cfg.get("ldap_bind_dn") or "").strip() or None
    conn = _connection(cfg, server, bind_dn, cfg.get("ldap_bind_parol") or None)
    try:
        if not conn.bind():
            raise LdapError("Xizmat hisobi bilan bog'lanib bo'lmadi: {0}", conn.result.get("description", ""))
        entries = _search_one(conn, base, _user_filter(cfg, login_esc), _ATTRS)
        if len(entries) != 1:
            log.info("LDAP: foydalanuvchi topilmadi yoki bir nechta: %s", sam)
            return None
        entry = entries[0]
        group = (cfg.get("ldap_guruh") or "").strip()
        if group:
            dn = escape_filter_chars(entry["dn"])
            flt = f"(|(member={dn})(uniqueMember={dn})(memberUid={login_esc}))"
            from ldap3 import BASE
            ok = conn.search(group, flt, search_scope=BASE, attributes=[])
            if not ok or not [e for e in conn.response or [] if e.get("type") == "searchResEntry"]:
                log.info("LDAP: %s guruhga a'zo emas", sam)
                return None
    finally:
        conn.unbind()

    user_conn = _connection(cfg, server, entry["dn"], password)
    try:
        if not user_conn.bind():
            return None
    finally:
        user_conn.unbind()
    return _result(sam, entry)


def _result(sam: str, entry) -> dict:
    return {
        "login": sam,
        "full_name": _first(entry, "displayName", "cn", "name")[:150],
        "telefon": _first(entry, "telephoneNumber", "mobile")[:30],
    }


def test_connection(cfg: dict, login: str = "", password: str = "") -> tuple:
    """Sozlamalar sahifasidagi "Ulanishni tekshirish": (ok, kalit, args).

    Login berilsa — shu foydalanuvchi bilan to'liq kirish sinovi, aks holda faqat
    serverga ulanish (va ldap rejimida xizmat hisobi bilan bog'lanish).
    """
    try:
        if login:
            res = authenticate(cfg, login, password)
            if res is None:
                return False, "Ulanish bor, lekin login/parol noto'g'ri yoki foydalanuvchi guruhga a'zo emas", ()
            return True, "Muvaffaqiyatli: {0} ({1}) kira oladi", (res["login"], res["full_name"] or "—")
        server = _servers(cfg)
        bind_dn = (cfg.get("ldap_bind_dn") or "").strip() if cfg.get("ldap_rejim") == "ldap" else ""
        conn = _connection(cfg, server, bind_dn or None, (cfg.get("ldap_bind_parol") or None) if bind_dn else None)
        try:
            if not conn.bind():
                return False, "Serverga ulanildi, lekin bog'lanish rad etildi: {0}", (conn.result.get("description", ""),)
        finally:
            conn.unbind()
        return True, "Serverga ulanish muvaffaqiyatli", ()
    except LdapError as e:
        return False, e.key, e.args_
