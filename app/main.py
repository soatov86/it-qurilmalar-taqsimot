from contextlib import asynccontextmanager
from datetime import date, datetime, time

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from markupsafe import Markup
from sqlalchemy import MetaData, Boolean, Date, DateTime, Float, Integer, String, delete, func, inspect, select, text, type_coerce, update
from sqlalchemy import and_, case, or_
from sqlalchemy.orm import Session, aliased, contains_eager, joinedload
import json
import logging
import os
import re

from . import audit, backup, crud, excel_io, inventar, models, schemas, security
from . import auth as auth_mod
from .auth import (
    clear_session,
    create_session,
    get_current_user_id,
    hash_password,
    login_rate_limited,
    needs_rehash,
    record_failed_login,
    reset_failed_logins,
    require_login,
    verify_password,
)
from .database import Base, engine, get_db, SessionLocal, database_label
from .i18n import LANG_COOKIE, LANGS, get_lang, js_dict, make_translator, normalize_lang
from .xlsx_fast import build_xlsx
from .listing import Page, any_column_filter, datetime_filter, like_pattern, paginate, status_filter, text_filter

# ---------- Ilova tayyorlash ----------
Base.metadata.create_all(bind=engine)


def _migrate_server_db(insp):
    """PostgreSQL / MySQL: modellarda bor, bazada yo'q ustunlarni qo'shish (kelajakdagi yangilanishlar uchun).
    Faqat NULL bo'lishi mumkin yoki standart qiymatli oddiy ustunlar qo'shiladi."""
    from sqlalchemy.schema import CreateColumn

    tables = set(insp.get_table_names())
    for table in Base.metadata.sorted_tables:
        if table.name not in tables:
            continue
        have = {c["name"] for c in insp.get_columns(table.name)}
        for col in table.columns:
            if col.name in have or col.primary_key:
                continue
            ddl = str(CreateColumn(col).compile(dialect=engine.dialect))
            if not col.nullable and col.server_default is None:
                default = col.default.arg if col.default is not None and not callable(col.default.arg) else None
                if default is None:
                    continue
                lit = "'" + str(default).replace("'", "''") + "'" if isinstance(default, str) else str(int(default))
                ddl = ddl.replace(" NOT NULL", "") + f" DEFAULT {lit} NOT NULL"
            with engine.begin() as conn:
                conn.execute(text(f"ALTER TABLE {table.name} ADD COLUMN {ddl}"))


def migrate_db():
    """Eski bazaga moslashuv: users.role, users.created_at, qurilmalar.status.

    Bu qadamlar eski SQLite bazalari uchun. PostgreSQL / MySQL bazasi doim joriy sxema bilan
    (create_all) yaratiladi — ularga faqat keyinchalik qo'shilgan ustunlar qo'shiladi.
    """
    from sqlalchemy import inspect, text
    from .database import IS_SQLITE

    insp = inspect(engine)
    if not IS_SQLITE:
        _migrate_server_db(insp)
        return
    if "users" in insp.get_table_names():
        cols = [c["name"] for c in insp.get_columns("users")]
        with engine.begin() as conn:
            if "role" not in cols:
                conn.execute(text("ALTER TABLE users ADD COLUMN role VARCHAR DEFAULT 'user' NOT NULL"))
                conn.execute(text("UPDATE users SET role = 'admin' WHERE login = 'admin'"))
            if "created_at" not in cols:
                conn.execute(text("ALTER TABLE users ADD COLUMN created_at DATETIME"))
            # Foydalanuvchi qo'shimcha ma'lumotlari: tabel raqami, telefon, izoh
            if "tabel_raqami" not in cols:
                conn.execute(text("ALTER TABLE users ADD COLUMN tabel_raqami VARCHAR(20)"))
            if "telefon" not in cols:
                conn.execute(text("ALTER TABLE users ADD COLUMN telefon VARCHAR(30)"))
            if "izoh" not in cols:
                conn.execute(text("ALTER TABLE users ADD COLUMN izoh TEXT"))
            # Kirish manbasi (local / ldap)
            if "auth_source" not in cols:
                conn.execute(text("ALTER TABLE users ADD COLUMN auth_source VARCHAR(10) DEFAULT 'local' NOT NULL"))
            # Xavfsizlik: parol muddati, majburiy almashtirish, sessiya versiyasi, ikki bosqichli kirish
            if "parol_ozgargan" not in cols:
                conn.execute(text("ALTER TABLE users ADD COLUMN parol_ozgargan DATETIME"))
            if "parol_almashtirish" not in cols:
                conn.execute(text("ALTER TABLE users ADD COLUMN parol_almashtirish BOOLEAN DEFAULT 0"))
            if "sessiya_versiya" not in cols:
                conn.execute(text("ALTER TABLE users ADD COLUMN sessiya_versiya INTEGER DEFAULT 0 NOT NULL"))
            if "totp_secret" not in cols:
                conn.execute(text("ALTER TABLE users ADD COLUMN totp_secret VARCHAR(64)"))
            if "totp_oxirgi" not in cols:
                conn.execute(text("ALTER TABLE users ADD COLUMN totp_oxirgi INTEGER"))
            if "zaxira_kodlar" not in cols:
                conn.execute(text("ALTER TABLE users ADD COLUMN zaxira_kodlar TEXT"))
    if "qurilmalar" in insp.get_table_names():
        qcols = [c["name"] for c in insp.get_columns("qurilmalar")]
        if "status" not in qcols:
            with engine.begin() as conn:
                conn.execute(
                    text("ALTER TABLE qurilmalar ADD COLUMN status VARCHAR DEFAULT 'qaytarilgan' NOT NULL")
                )
                # Faol taqsimoti bo'lgan qurilmalarni 'berilgan' qilish
                conn.execute(
                    text(
                        "UPDATE qurilmalar SET status = 'berilgan' WHERE id IN "
                        "(SELECT qurilma_id FROM taqsimotlar WHERE qaytarilgan_vaqti IS NULL)"
                    )
                )
        if "berilgan_sana" not in qcols:
            with engine.begin() as conn:
                conn.execute(text("ALTER TABLE qurilmalar ADD COLUMN berilgan_sana DATE"))
        if "created_at" not in qcols:
            with engine.begin() as conn:
                conn.execute(text("ALTER TABLE qurilmalar ADD COLUMN created_at DATETIME"))
        if "updated_at" not in qcols:
            with engine.begin() as conn:
                conn.execute(text("ALTER TABLE qurilmalar ADD COLUMN updated_at DATETIME"))
        # seria_raqami: unique index (eski bazalar uchun) — faqat dublikat bo'lmasa
        with engine.begin() as conn:
            dup = conn.execute(
                text("SELECT COUNT(*) FROM (SELECT 1 FROM qurilmalar GROUP BY seria_raqami HAVING COUNT(*) > 1)")
            ).scalar()
            if not dup:
                conn.execute(
                    text("CREATE UNIQUE INDEX IF NOT EXISTS ix_qurilmalar_seria_raqami ON qurilmalar(seria_raqami)")
                )
    if "xodimlar" in insp.get_table_names():
        xcols = [c["name"] for c in insp.get_columns("xodimlar")]
        with engine.begin() as conn:
            if "telefon" not in xcols:
                conn.execute(text("ALTER TABLE xodimlar ADD COLUMN telefon VARCHAR(30)"))
            if "izoh" not in xcols:
                conn.execute(text("ALTER TABLE xodimlar ADD COLUMN izoh TEXT"))
            if "created_at" not in xcols:
                conn.execute(text("ALTER TABLE xodimlar ADD COLUMN created_at DATETIME"))
            if "updated_at" not in xcols:
                conn.execute(text("ALTER TABLE xodimlar ADD COLUMN updated_at DATETIME"))
        # tabel_raqami: 4 belgidan oshadiganlarni oxirgi 4 belgiga qisqartirish
        with engine.begin() as conn:
            long_rows = conn.execute(
                text("SELECT id, tabel_raqami FROM xodimlar WHERE LENGTH(tabel_raqami) > 4")
            ).fetchall()
            for xid, tbl in long_rows:
                new_tbl = tbl[-4:]
                conflict = conn.execute(
                    text("SELECT 1 FROM xodimlar WHERE tabel_raqami = :t AND id != :id LIMIT 1"),
                    {"t": new_tbl, "id": xid},
                ).fetchone()
                if not conflict:
                    conn.execute(
                        text("UPDATE xodimlar SET tabel_raqami = :t WHERE id = :id"),
                        {"t": new_tbl, "id": xid},
                    )
    if "taqsimotlar" in insp.get_table_names():
        # Eski schema: bergan_vaqti/qaytarilgan_vaqti -> vaqt (+ vaqtinchalik faol)
        tcols = [c["name"] for c in insp.get_columns("taqsimotlar")]
        if "vaqt" not in tcols:
            with engine.begin() as conn:
                conn.execute(text("ALTER TABLE taqsimotlar ADD COLUMN vaqt DATETIME"))
                conn.execute(text("ALTER TABLE taqsimotlar ADD COLUMN faol BOOLEAN DEFAULT 1 NOT NULL"))
                # vaqt: qaytarilgan bo'lsa qaytarilgan vaqti, aks holda bergan vaqti
                conn.execute(text("UPDATE taqsimotlar SET vaqt = COALESCE(qaytarilgan_vaqti, bergan_vaqti)"))
                # faol: qaytarilmagan bo'lsa 1 (berilgan), qaytarilgan bo'lsa 0
                conn.execute(text("UPDATE taqsimotlar SET faol = CASE WHEN qaytarilgan_vaqti IS NULL THEN 1 ELSE 0 END"))
                # Eski alohida vaqt ustunlarini olib tashlash
                conn.execute(text("ALTER TABLE taqsimotlar DROP COLUMN bergan_vaqti"))
                conn.execute(text("ALTER TABLE taqsimotlar DROP COLUMN qaytarilgan_vaqti"))
        # faol ustuni endi kerak emas: faollik qurilma.status va eng so'nggi yozuv asosida aniqlanadi
        tcols2 = [c["name"] for c in inspect(engine).get_columns("taqsimotlar")]
        if "faol" in tcols2:
            with engine.begin() as conn:
                conn.execute(text("ALTER TABLE taqsimotlar DROP COLUMN faol"))
    # Audit: qaysi foydalanuvchi amalni bajargan (created_by / updated_by)
    for table in ("xodimlar", "qurilmalar", "users", "taqsimotlar"):
        if table in insp.get_table_names():
            tcols = [c["name"] for c in insp.get_columns(table)]
            with engine.begin() as conn:
                if "created_by" not in tcols:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN created_by INTEGER"))
                if "updated_by" not in tcols:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN updated_by INTEGER"))
    # Tezlik uchun indekslar (katta hajmdagi bazada so'rovlar to'liq jadvalni ko'rib chiqmasligi uchun)
    with engine.begin() as conn:
        tables = set(insp.get_table_names())
        if "taqsimotlar" in tables:
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_taqsimotlar_qurilma_vaqt ON taqsimotlar(qurilma_id, vaqt, id)"))
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_taqsimotlar_xodim ON taqsimotlar(xodim_id)"))
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_taqsimotlar_vaqt ON taqsimotlar(vaqt, id)"))
        if "qurilmalar" in tables:
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_qurilmalar_status ON qurilmalar(status)"))
    # Taqsimot (Qurilmalar statusi) endi faqat ko'rish (read-only): eski add/edit/delete huquqlarini tozalash
    if "permissions" in insp.get_table_names():
        with engine.begin() as conn:
            conn.execute(
                text("UPDATE permissions SET can_add = 0, can_edit = 0, can_delete = 0 WHERE page = 'taqsimot'")
            )


migrate_db()


def _start_password_clock():
    """Parol muddati yangi funksiya qo'shilgan paytdan hisoblanadi (eski foydalanuvchilar darhol bloklanmasin)."""
    with engine.begin() as conn:
        conn.execute(update(models.User).where(models.User.parol_ozgargan.is_(None))
                     .values(parol_ozgargan=datetime.now().replace(microsecond=0)))


_start_password_clock()


def init_admin():
    """Birinchi ishga tushirishda admin yaratadi.

    Parol ADMIN_PASSWORD muhit o'zgaruvchisidan olinadi; berilmagan bo'lsa — "admin"
    (bu holda logga ogohlantirish yoziladi: kirgach parolni albatta almashtiring).
    """
    db = next(get_db())
    try:
        if db.query(models.User).count() == 0:
            password = os.environ.get("ADMIN_PASSWORD") or "admin"
            if password == "admin":
                print("OGOHLANTIRISH: standart admin/admin yaratildi - kirgach parolni almashtiring "
                      "(yoki birinchi ishga tushirishda ADMIN_PASSWORD muhit o'zgaruvchisini bering).")
            admin = models.User(
                login="admin",
                password_hash=hash_password(password),
                full_name="Administrator",
                role="admin",
            )
            db.add(admin)
            db.commit()
        # admin login doimiy admin rolga ega bo'lishi kerak
        a = db.query(models.User).filter(models.User.login == "admin").first()
        if a and a.role != "admin":
            a.role = "admin"
            db.commit()
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_admin()
    backup.start_scheduler()
    yield
    backup.stop_scheduler()


async def csrf_guard(request: Request):
    """Barcha POST so'rovlar uchun CSRF tekshiruvi (Origin/Referer + sessiya tokeni)."""
    if await security.csrf_failure(request):
        raise HTTPException(status_code=403, detail="CSRF")


app = FastAPI(title="IT Qurilmalar Taqsimot Tizimi", lifespan=lifespan, dependencies=[Depends(csrf_guard)])


class AccountActionRequired(Exception):
    """Foydalanuvchi avval parolini almashtirishi yoki ikki bosqichli kirishni yoqishi kerak."""

    def __init__(self, reason: str):
        self.reason = reason


@app.exception_handler(AccountActionRequired)
async def account_action_handler(request: Request, exc: AccountActionRequired):
    return RedirectResponse(f"/profil?majburiy={exc.reason}", status_code=302)
app.mount("/static", StaticFiles(directory=os.path.join(os.path.dirname(__file__), "..", "static")), name="static")
templates = Jinja2Templates(directory=os.path.join(os.path.dirname(__file__), "..", "templates"))

# Template'ga qo'shimcha filterlar
templates.env.filters["sana"] = lambda d: d.strftime("%d.%m.%Y") if d else "—"
templates.env.filters["vaqt"] = lambda d: d.strftime("%d.%m.%Y %H:%M:%S") if d else "—"
templates.env.filters["sana_iso"] = lambda d: d.isoformat() if d else ""
templates.env.filters["datetime_local"] = lambda d: d.strftime("%Y-%m-%dT%H:%M:%S") if d else ""


def _hajm(n) -> str:
    """Fayl hajmi: 1.2 MB, 340 KB."""
    n = float(n or 0)
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit in ("B", "KB") else f"{n:.1f} {unit}"
        n /= 1024


templates.env.filters["hajm"] = _hajm


def _wbr(s) -> Markup:
    """Uzun nomni "_" dan keyin bo'linadigan qilish (matn ekranlanadi, faqat <wbr> qo'shiladi)."""
    return Markup.escape(s or "").replace("_", Markup("_<wbr>"))


templates.env.filters["wbr"] = _wbr


def _operator_label(record):
    """So'nggi amalni bajargan foydalanuvchi (updated_by, yo'q bo'lsa created_by)."""
    user = None
    if getattr(record, "updated_by", None) is not None:
        user = record.updated_by_user
    elif getattr(record, "created_by", None) is not None:
        user = record.created_by_user
    return user.login if user else "—"


templates.env.filters["operator"] = _operator_label


def _icon(name: str, cls: str = "") -> Markup:
    """SVG ikon (base.html dagi sprite'dan): {{ icon('edit') }}."""
    extra = f" {cls}" if cls else ""
    return Markup(f'<svg class="i{extra}" aria-hidden="true"><use href="#i-{name}"/></svg>')


templates.env.globals["icon"] = _icon
templates.env.globals["maydon_qiymat"] = crud.maydon_qiymat_korinish


# ---------- Yordamchi funksiyalar ----------
def redirect(path: str, status_code: int = 302) -> RedirectResponse:
    """302 redirect: brauzer redirect'dan keyin metodni GET'ga o'zgartiradi."""
    return RedirectResponse(path, status_code=status_code)


def error_redirect(base: str, exc: Exception) -> RedirectResponse:
    """Xato xabarini toza (detail) olib, URL-encoding qilib redirect qaytaradi.

    HTTPException uchun `detail` (status kod prefiksisiz), boshqalar uchun `str()`.
    Xabar matnidagi maxsus belgilar (&, #, probol) URL'ga buzmaslik uchun kodlanadi.
    """
    from urllib.parse import quote

    from pydantic import ValidationError

    if isinstance(exc, ValidationError):
        # Pydantic xatosi: birinchi xatoni "maydon: sabab" ko'rinishida qisqa chiqarish
        err = exc.errors()[0]
        field = ".".join(str(p) for p in err.get("loc", ()))
        msg = f"Noto'g'ri qiymat ({field}): {err.get('msg', '')}"
    else:
        msg = exc.detail if hasattr(exc, "detail") else str(exc)
    return redirect(f"{base}?msg={quote(str(msg), safe='')}&kind=error")


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    """401 (login qilinmagan) -> /login, 403 (ruhsat yo'q) -> rad sahifasi."""
    if exc.status_code == 401:
        # GET sahifadan kelgan bo'lsa, logindan keyin o'sha sahifaga qaytish (masalan, QR skanerlanganda)
        if request.method == "GET" and request.url.path not in ("/", "/login"):
            from urllib.parse import quote
            target = request.url.path + (("?" + request.url.query) if request.url.query else "")
            return RedirectResponse("/login?next=" + quote(target, safe=""), status_code=302)
        return RedirectResponse("/login", status_code=302)
    if exc.status_code == 403 and exc.detail == "CSRF":
        return templates.TemplateResponse(request, "access_denied.html", context(
            request, denied_title="Xavfsizlik tekshiruvidan o'tmadi",
            denied_lines=["So'rov boshqa saytdan yuborilgan yoki sahifa eskirgan (masalan, qayta kirganingizdan keyin).",
                          "Sahifani yangilab, amalni qaytadan bajaring."]), status_code=403)
    if exc.status_code == 403:
        return templates.TemplateResponse(request, "access_denied.html", context(request), status_code=403)
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


def current_user(request: Request, db: Session):
    """Sessiyadagi FAOL foydalanuvchi (yo'q, o'chirilgan yoki bloklangan bo'lsa — None).

    Admin foydalanuvchini o'chirsa (is_active=False), uning ochiq sessiyasi ham
    keyingi so'rovdayoq ishlamay qoladi.
    """
    sess = auth_mod.get_session(request)
    if sess is None:
        return None
    user = crud.get_user_by_id(db, sess[0])
    if user is None or user.is_active is False:
        return None
    # Parol almashtirilgan yoki admin sessiyalarni bekor qilgan bo'lsa — eski cookie yaroqsiz
    if (user.sessiya_versiya or 0) != sess[1]:
        return None
    audit.set_actor(db, user, _client_ip(request))
    return user


def account_gate(db: Session, user: models.User) -> None:
    """Parolni almashtirish (muddati o'tgan / admin talab qilgan) yoki majburiy ikki bosqichli kirish
    sozlanmagan bo'lsa — boshqa sahifalar o'rniga profil sahifasiga yo'naltiriladi."""
    cfg = crud.get_sozlamalar(db)
    if security.must_change_password(user, cfg):
        raise AccountActionRequired("parol")
    if security.two_factor_required(user, cfg) and not user.totp_secret:
        raise AccountActionRequired("2fa")


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


def require_perm(request: Request, db: Session, page: str, action: str) -> models.User:
    """Sahifa/amal uchun ruxsat tekshiradi. Yo'q bo'lsa 403."""
    user = current_user(request, db)
    if user is None:
        raise HTTPException(status_code=401, detail="Avval tizimga kiring")
    account_gate(db, user)
    if not crud.user_has_perm(db, user, page, action):
        raise HTTPException(status_code=403, detail="Ruxsat yo'q")
    return user


def first_allowed_page(db: Session, user: models.User) -> str:
    """Foydalanuvchi ko'ra olgan birinchi sahifa (login keyingi yo'nalish)."""
    for page in models.PERM_PAGES:
        if "view" in models.PAGE_ACTIONS.get(page, []) and crud.user_has_perm(db, user, page, "view"):
            return models.PAGE_PATHS[page]
    return "/dashboard"


def require_admin(request: Request, db: Session) -> models.User:
    """Admin panel uchun: faqat admin rol."""
    user = current_user(request, db)
    if user is None:
        raise HTTPException(status_code=401, detail="Avval tizimga kiring")
    account_gate(db, user)
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Faqat admin kirishi mumkin")
    return user


def context(request: Request, **kwargs):
    db = SessionLocal()
    try:
        user = current_user(request, db)
        perms = crud.get_permissions_map(db, user.id) if user else {}
        logo_row = db.get(models.Sozlama, "logo")
        logo_url = f"/logo?v={logo_row.qiymat.rsplit('.', 1)[0][-10:]}" if logo_row and logo_row.qiymat else None
        if user and user.role == "admin":
            perms = {
                page: {action: True for action in models.PERM_ACTIONS}
                for page in models.PERM_PAGES
            }
    finally:
        db.close()
    lang = get_lang(request)
    ctx = {
        "request": request,
        "user": user,
        "perms": perms,
        # Ko'p tillilik
        "lang": lang,
        "langs": LANGS,
        "_": make_translator(lang),
        "i18n_js": js_dict(lang),
        "device_types": models.DEVICE_TYPES,
        "logo_url": logo_url,
        "today": date.today().isoformat(),
        "now": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
        "csrf_token": security.csrf_token(request.cookies.get(auth_mod.SESSION_NAME)),
    }
    ctx.update(kwargs)
    return ctx


def flash(request: Request, message: str = "", kind: str = "success"):
    """Oddiy flash xabar (session cookie orqali emas, query param bilan)."""
    if message:
        from urllib.parse import urlencode

        base = str(request.url.path)
        query = request.query_string.decode()
        params = dict(p.split("=", 1) for p in query.split("&") if "=" in p) if query else {}
        params["msg"] = message
        params["msg_kind"] = kind
        return f"{base}?{urlencode(params)}"
    return str(request.url.path)



# ---------- Til tanlash ----------
@app.get("/lang/{code}")
def set_language(code: str, next: str = "/"):
    """Interfeys tilini o'zgartiradi (cookie) va oldingi sahifaga qaytaradi."""
    # Faqat ichki yo'l (ochiq redirect'dan himoya)
    if not next.startswith("/") or next.startswith("//"):
        next = "/"
    resp = RedirectResponse(next, status_code=302)
    resp.set_cookie(LANG_COOKIE, normalize_lang(code), max_age=365 * 24 * 3600, samesite="lax")
    return resp


# ---------- Auth route'lar ----------
@app.get("/", response_class=HTMLResponse)
def home(request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if user is None:
        return redirect("/login", status_code=302)
    account_gate(db, user)
    return redirect(first_allowed_page(db, user), status_code=302)


def _safe_next(next_url: str | None) -> str | None:
    """Faqat shu saytdagi yo'l (ochiq redirect'dan himoya)."""
    if next_url and next_url.startswith("/") and not next_url.startswith("//") and "\\" not in next_url \
            and not next_url.startswith("/login"):
        return next_url
    return None


@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request, error: str = None, next: str = None, restored: str = None,
               db: Session = Depends(get_db)):
    user = current_user(request, db)
    if user is not None:
        return redirect(_safe_next(next) or first_allowed_page(db, user), status_code=302)
    info = "Baza zaxira nusxadan tiklandi. Qaytadan tizimga kiring." if restored else None
    return templates.TemplateResponse(request, "login.html",
                                      context(request, error=error, info=info, next=_safe_next(next)))


def _authenticate(db: Session, login: str, password: str):
    """(user, xato) — mahalliy parol yoki AD/LDAP orqali tekshirish.

    xato: None | "bad" (login/parol noto'g'ri) | "ldap_down" (domen serveri javob bermadi).
    AD orqali birinchi kirgan foydalanuvchi (sozlamada yoqilgan bo'lsa) huquqsiz yaratiladi.
    """
    from . import ldap_auth

    login = (login or "").strip()
    user = crud.get_user_by_login(db, login)
    if user is not None and user.auth_source != "ldap":
        return (user, None) if verify_password(password, user.password_hash) else (None, "bad")

    cfg = crud.get_sozlamalar(db)
    if not ldap_auth.enabled(cfg):
        return None, "bad"
    sam = ldap_auth.normalize_login(login)
    if user is None:
        user = crud.get_user_by_login(db, sam)
        if user is not None and user.auth_source != "ldap":
            # Shu nomdagi mahalliy foydalanuvchi bor — AD hisobi uni egallab ololmaydi
            return None, "bad"
    try:
        info = ldap_auth.authenticate(cfg, login, password)
    except ldap_auth.LdapError as e:
        logging.getLogger("it_hisobot.ldap").warning("LDAP xatosi: %s %s", e.key, e.args_)
        return None, "ldap_down"
    if info is None:
        return None, "bad"
    if user is None:
        if cfg.get("ldap_avto") != "1":
            return None, "bad"
        if len(info["login"]) > 50:
            return None, "bad"
        try:
            user = models.User(login=info["login"], password_hash=crud.LDAP_PASSWORD_HASH, auth_source="ldap",
                               full_name=info["full_name"], telefon=info["telefon"] or None, role="user",
                               izoh="Active Directory orqali avtomatik yaratildi")
            db.add(user)
            db.commit()
            db.refresh(user)
        except Exception:
            db.rollback()
            return None, "bad"
    else:
        # Ism va telefonni AD'dagi ma'lumot bilan yangilab turish
        changed = False
        if info["full_name"] and user.full_name != info["full_name"]:
            user.full_name, changed = info["full_name"], True
        if info["telefon"] and not user.telefon:
            user.telefon, changed = info["telefon"], True
        if changed:
            db.commit()
    return user, None


@app.post("/login")
def login_submit(
    request: Request,
    login: str = Form(...),
    password: str = Form(...),
    next: str = Form(None),
    db: Session = Depends(get_db),
):
    nxt = _safe_next(next)
    ip = request.client.host if request.client else "unknown"
    # Rate limit: oyna ichida juda ko'p muvaffaqiyatsiz urinish bo'lsa,
    # loginni vaqtincha bloklaymiz (brute-force himoyasi).
    if login_rate_limited(ip):
        return templates.TemplateResponse(
            request, "login.html",
            context(request, error="Urinishlar juda ko'p. Iltimos, 15 daqiqadan so'ng qayta urinib ko'ring.", next=nxt),
            status_code=429,
        )
    user, err = _authenticate(db, login, password)
    if err == "ldap_down":
        return templates.TemplateResponse(
            request, "login.html",
            context(request, error="Domen serveriga ulanib bo'lmadi. Keyinroq urinib ko'ring yoki administratorga murojaat qiling.", next=nxt),
            status_code=503,
        )
    if user is None:
        record_failed_login(ip)
        audit.log_commit(db, "kirish_xato", "foydalanuvchi", None, (login or "").strip()[:50],
                         actor=(None, (login or "").strip()[:50], ip))
        return templates.TemplateResponse(
            request, "login.html", context(request, error="Login yoki parol noto'g'ri", next=nxt), status_code=401
        )
    # O'chirilgan (bloklangan) foydalanuvchi kira olmaydi
    if user.is_active is False:
        audit.log_commit(db, "kirish_xato", "foydalanuvchi", user.id, user.login,
                         {"is_active": [None, False]}, actor=(user.id, user.login, ip))
        return templates.TemplateResponse(
            request, "login.html",
            context(request, error="Hisobingiz o'chirilgan. Administratorga murojaat qiling.", next=nxt),
            status_code=403,
        )
    # Parol eski formatda (SHA-256) bo'lsa, yangi KDF (scrypt) bilan shaffof qayta hash qilish
    if user.auth_source != "ldap" and needs_rehash(user.password_hash):
        with audit.suppressed(db):  # format yangilanishi — parol o'zgarmadi, jurnalga yozilmaydi
            user.password_hash = hash_password(password)
            db.commit()
    audit.set_actor(db, user, ip)
    cfg = crud.get_sozlamalar(db)
    # Parol joriy talablarga mos kelmasa (sozlamada yoqilgan bo'lsa) — kirgandan so'ng almashtirish shart
    if (user.auth_source != "ldap" and cfg.get("parol_kuchsiz_almashtir") == "1" and not user.parol_almashtirish
            and security.check_password(password, cfg, user.login)):
        user.parol_almashtirish = True
        db.commit()
    if user.totp_secret:
        # Ikkinchi bosqich: ilovadagi kod (sessiya hali ochilmaydi)
        resp = RedirectResponse("/login/2fa", status_code=302)
        auth_mod.set_pending(resp, request, user.id, user.sessiya_versiya or 0, nxt)
        return resp
    return _finish_login(request, db, user, ip, nxt)


def _finish_login(request: Request, db: Session, user: models.User, ip: str, nxt: str | None, usul: str | None = None):
    reset_failed_logins(ip)
    audit.set_actor(db, user, ip)
    audit.log_commit(db, "kirish", "foydalanuvchi", user.id, user.login, {"tasdiq": [None, usul]} if usul else None)
    request.response = RedirectResponse(nxt or first_allowed_page(db, user), status_code=302)
    create_session(request, user.id, user.sessiya_versiya or 0)
    auth_mod.clear_pending(request.response)
    return request.response


def _pending_user(request: Request, db: Session):
    p = auth_mod.get_pending(request)
    if not p:
        return None, None
    user = crud.get_user_by_id(db, p.get("user_id"))
    if user is None or user.is_active is False or not user.totp_secret or (user.sessiya_versiya or 0) != p.get("v"):
        return None, None
    return user, p


@app.get("/login/2fa", response_class=HTMLResponse)
def login_2fa_page(request: Request, db: Session = Depends(get_db)):
    user, _p = _pending_user(request, db)
    if user is None:
        return redirect("/login?error=" + "Vaqt tugadi. Qaytadan kiring", status_code=302)
    return templates.TemplateResponse(request, "login_2fa.html", context(request, pending_login=user.login))


@app.post("/login/2fa")
def login_2fa_submit(request: Request, kod: str = Form(""), db: Session = Depends(get_db)):
    ip = request.client.host if request.client else "unknown"
    user, p = _pending_user(request, db)
    if user is None:
        return redirect("/login?error=" + "Vaqt tugadi. Qaytadan kiring", status_code=302)
    if login_rate_limited(ip):
        return templates.TemplateResponse(request, "login_2fa.html", context(
            request, pending_login=user.login,
            error="Urinishlar juda ko'p. Iltimos, 15 daqiqadan so'ng qayta urinib ko'ring."), status_code=429)
    kod = (kod or "").strip()
    usul = None
    with audit.suppressed(db):  # kod hisoblagichi / ishlatilgan zaxira kod — alohida yozuv emas
        step = security.verify_totp(user.totp_secret, kod, user.totp_oxirgi)
        if step is not None:
            user.totp_oxirgi = step
            usul = "ilova"
        elif any(ch.isalpha() for ch in kod):
            left = security.use_recovery_code(user.zaxira_kodlar, kod)
            if left is not None:
                user.zaxira_kodlar = left
                usul = "zaxira_kod"
        if usul:
            db.commit()
    if usul is None:
        record_failed_login(ip)
        audit.log_commit(db, "kirish_xato", "foydalanuvchi", user.id, user.login, {"tasdiq": [None, "xato"]},
                         actor=(user.id, user.login, ip))
        return templates.TemplateResponse(request, "login_2fa.html", context(
            request, pending_login=user.login, error="Kod noto'g'ri yoki eskirgan"), status_code=401)
    return _finish_login(request, db, user, ip, _safe_next(p.get("next")), usul)


@app.post("/logout")
def logout(request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if user is not None:
        audit.log_commit(db, "chiqish", "foydalanuvchi", user.id, user.login)
    request.response = RedirectResponse("/login", status_code=302)
    clear_session(request)
    auth_mod.clear_pending(request.response)
    return request.response


# ---------- Profil: parol, ikki bosqichli kirish, sessiyalar ----------
def _profil_redirect(request: Request, msg: str, error: bool = False, anchor: str = "", args=()):
    from urllib.parse import quote
    text_ = make_translator(get_lang(request))(msg, *args)
    return redirect(f"/profil?msg={quote(text_, safe='')}{'&kind=error' if error else ''}{anchor}")


def _require_user(request: Request, db: Session) -> models.User:
    user = current_user(request, db)
    if user is None:
        raise HTTPException(status_code=401, detail="Avval tizimga kiring")
    return user


def _renew_session(request: Request, user: models.User, target: str):
    """Sessiya versiyasi oshirilgandan keyin joriy brauzer uchun yangi cookie."""
    request.response = RedirectResponse(target, status_code=302)
    create_session(request, user.id, user.sessiya_versiya or 0)
    return request.response


@app.get("/profil", response_class=HTMLResponse)
def profil_page(request: Request, majburiy: str = None, db: Session = Depends(get_db)):
    user = _require_user(request, db)
    cfg = crud.get_sozlamalar(db)
    # Majburiy talab bajarilgan bo'lsa — eslatma ko'rsatilmaydi
    if majburiy == "parol" and not security.must_change_password(user, cfg):
        majburiy = None
    if majburiy == "2fa" and (user.totp_secret or not security.two_factor_required(user, cfg)):
        majburiy = None
    _ = make_translator(get_lang(request))
    return templates.TemplateResponse(request, "profil.html", context(
        request, majburiy=majburiy, msg=request.query_params.get("msg"),
        parol_talab=security.policy_hint(cfg, _), parol_min=security.policy(cfg)["min"],
        parol_muddati=security.policy(cfg)["muddat"],
        parol_eskirgan=security.password_expired(user, cfg),
        ikki_bosqich_majburiy=security.two_factor_required(user, cfg),
        zaxira_kodlar_soni=security.recovery_count(user.zaxira_kodlar)))


@app.post("/profil/parol")
def profil_parol(request: Request, joriy: str = Form(""), yangi: str = Form(""), tasdiq: str = Form(""),
                 db: Session = Depends(get_db)):
    user = _require_user(request, db)
    if user.auth_source == "ldap":
        return _profil_redirect(request, "Active Directory foydalanuvchisining paroli domenda o'zgartiriladi", True, "#parol")
    if not verify_password(joriy, user.password_hash):
        return _profil_redirect(request, "Joriy parol noto'g'ri", True, "#parol")
    if yangi != tasdiq:
        return _profil_redirect(request, "Yangi parol va tasdiq bir xil emas", True, "#parol")
    if yangi == joriy:
        return _profil_redirect(request, "Yangi parol eskisidan farq qilishi kerak", True, "#parol")
    errors = security.check_password(yangi, crud.get_sozlamalar(db), user.login)
    if errors:
        return _profil_redirect(request, errors[0][0], True, "#parol", errors[0][1])
    crud.reset_password(db, user, yangi, must_change=False)
    _ = make_translator(get_lang(request))
    from urllib.parse import quote
    return _renew_session(request, user, "/profil?msg=" + quote(_("Parol almashtirildi. Boshqa qurilmalardagi sessiyalar yopildi."), safe=""))


@app.post("/profil/sessiyalar")
def profil_sessiyalar(request: Request, db: Session = Depends(get_db)):
    user = _require_user(request, db)
    user.sessiya_versiya = (user.sessiya_versiya or 0) + 1
    db.commit()
    _ = make_translator(get_lang(request))
    from urllib.parse import quote
    return _renew_session(request, user, "/profil?msg=" + quote(_("Boshqa qurilmalardagi sessiyalar yopildi"), safe=""))


def _issuer(db: Session) -> str:
    org = (crud.get_sozlamalar(db).get("org_nomi") or "").strip()
    return f"IT Qurilmalar ({org})" if org else "IT Qurilmalar"


def _render_2fa_setup(request: Request, db: Session, user: models.User, secret: str, error: str | None = None):
    import segno
    token = auth_mod.setup_serializer().dumps({"uid": user.id, "s": secret})
    uri = security.otpauth_uri(secret, user.login, _issuer(db))
    svg = segno.make(uri, error="m").svg_inline(border=2, scale=4, omitsize=True, svgclass="qr", lineclass=None)
    return templates.TemplateResponse(request, "profil_2fa.html", context(
        request, qr_svg=Markup(svg), secret_text=security.format_secret(secret), token=token, error=error),
        status_code=400 if error else 200)


@app.get("/profil/2fa", response_class=HTMLResponse)
def profil_2fa_page(request: Request, db: Session = Depends(get_db)):
    user = _require_user(request, db)
    if user.totp_secret:
        return redirect("/profil#ikki-bosqich")
    return _render_2fa_setup(request, db, user, security.new_secret())


def _show_codes(request: Request, codes: list, yangi: bool):
    return templates.TemplateResponse(request, "profil_kodlar.html", context(request, kodlar=codes, yangi=yangi))


@app.post("/profil/2fa")
def profil_2fa_enable(request: Request, token: str = Form(""), kod: str = Form(""), db: Session = Depends(get_db)):
    user = _require_user(request, db)
    if user.totp_secret:
        return redirect("/profil#ikki-bosqich")
    try:
        data = auth_mod.setup_serializer().loads(token, max_age=15 * 60)
        if data.get("uid") != user.id:
            raise ValueError
        secret = data["s"]
    except Exception:  # noqa: BLE001
        return _profil_redirect(request, "Sozlash vaqti tugadi. Qaytadan boshlang", True, "#ikki-bosqich")
    step = security.verify_totp(secret, kod)
    if step is None:
        return _render_2fa_setup(request, db, user, secret, "Kod noto'g'ri. Telefondagi soat to'g'riligini tekshiring")
    codes, hashes = security.new_recovery_codes()
    user.totp_secret, user.totp_oxirgi, user.zaxira_kodlar = secret, step, hashes
    db.commit()
    return _show_codes(request, codes, True)


def _check_second_factor(user: models.User, kod: str) -> bool:
    """Ilova kodi yoki zaxira kod (zaxira kod ishlatilsa — o'chiriladi). Chaqiruvchi commit qiladi."""
    step = security.verify_totp(user.totp_secret, kod, user.totp_oxirgi)
    if step is not None:
        user.totp_oxirgi = step
        return True
    left = security.use_recovery_code(user.zaxira_kodlar, kod)
    if left is not None:
        user.zaxira_kodlar = left
        return True
    return False


@app.post("/profil/2fa/ochirish")
def profil_2fa_disable(request: Request, kod: str = Form(""), db: Session = Depends(get_db)):
    user = _require_user(request, db)
    if not user.totp_secret:
        return redirect("/profil#ikki-bosqich")
    if security.two_factor_required(user, crud.get_sozlamalar(db)):
        return _profil_redirect(request, "Ikki bosqichli kirish siz uchun majburiy — uni o'chirib bo'lmaydi", True, "#ikki-bosqich")
    if not _check_second_factor(user, kod):
        db.rollback()
        return _profil_redirect(request, "Kod noto'g'ri yoki eskirgan", True, "#ikki-bosqich")
    user.totp_secret = user.totp_oxirgi = user.zaxira_kodlar = None
    db.commit()
    return _profil_redirect(request, "Ikki bosqichli kirish o'chirildi", anchor="#ikki-bosqich")


@app.post("/profil/2fa/kodlar")
def profil_2fa_codes(request: Request, kod: str = Form(""), db: Session = Depends(get_db)):
    user = _require_user(request, db)
    if not user.totp_secret:
        return redirect("/profil#ikki-bosqich")
    if not _check_second_factor(user, kod):
        db.rollback()
        return _profil_redirect(request, "Kod noto'g'ri yoki eskirgan", True, "#ikki-bosqich")
    codes, user.zaxira_kodlar = security.new_recovery_codes()
    db.commit()
    return _show_codes(request, codes, False)


# ---------- Dashboard ----------
@app.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request, db: Session = Depends(get_db)):
    require_perm(request, db, "dashboard", "view")
    stat = crud.get_statistika(db)
    return templates.TemplateResponse(request, "dashboard.html", context(request, stat=stat))



# ---------- Xodimlar ----------
def _xodim_query(db: Session, as_rows: bool = False):
    """Xodimlar ro'yxati so'rovi + ustun filtrlari (sahifa va Excel eksport uchun umumiy)."""
    X = models.Xodim
    u_upd, u_cr = aliased(models.User), aliased(models.User)
    vaqt = func.coalesce(X.updated_at, X.created_at)
    operator = func.coalesce(u_upd.login, u_cr.login)
    cols = (X.tabel_raqami, X.ism_familiyasi, X.telefon, X.bo_lim_kodi, X.bo_lim_nomi, X.izoh, vaqt, operator)
    query = (
        (db.query(*cols).select_from(X) if as_rows else db.query(X))
        .outerjoin(u_upd, X.updated_by == u_upd.id)
        .outerjoin(u_cr, X.created_by == u_cr.id)
        .order_by(X.ism_familiyasi, X.id)
    )
    # Ustunlar tartibi shablondagi bilan bir xil: tabel, ism, telefon, kod, nom, izoh, vaqt, foydalanuvchi
    filters = [
        text_filter(X.tabel_raqami),
        text_filter(X.ism_familiyasi),
        text_filter(X.telefon),
        text_filter(X.bo_lim_kodi),
        text_filter(X.bo_lim_nomi),
        text_filter(X.izoh),
        datetime_filter(vaqt),
        text_filter(operator),
    ]
    return query, filters


@app.get("/xodimlar", response_class=HTMLResponse)
def xodimlar_page(request: Request, db: Session = Depends(get_db)):
    require_perm(request, db, "xodimlar", "view")
    query, filters = _xodim_query(db)
    pg = paginate(request, query, filters)
    return templates.TemplateResponse(
        request, "xodimlar.html", context(request, xodimlar=pg.items, pg=pg, msg=request.query_params.get("msg"))
    )


@app.post("/xodimlar/create")
def xodim_create(
    request: Request,
    tabel_raqami: str = Form(...),
    ism_familiyasi: str = Form(...),
    telefon: str = Form(""),
    bo_lim_kodi: str = Form(...),
    bo_lim_nomi: str = Form(...),
    izoh: str = Form(""),
    db: Session = Depends(get_db),
):
    user = require_perm(request, db, "xodimlar", "add")
    try:
        data = schemas.XodimCreate(
            tabel_raqami=tabel_raqami.strip(),
            ism_familiyasi=ism_familiyasi.strip(),
            telefon=telefon.strip() or None,
            bo_lim_kodi=bo_lim_kodi.strip(),
            bo_lim_nomi=bo_lim_nomi.strip(),
            izoh=(izoh or "").strip() or None,
        )
        crud.create_xodim(db, data, user.id)
    except Exception as e:
        return error_redirect("/xodimlar", e)
    return redirect("/xodimlar?msg=Xodim qo'shildi")


@app.post("/xodimlar/{xodim_id}/update")
def xodim_update(
    request: Request,
    xodim_id: int,
    tabel_raqami: str = Form(...),
    ism_familiyasi: str = Form(...),
    telefon: str = Form(""),
    bo_lim_kodi: str = Form(...),
    bo_lim_nomi: str = Form(...),
    izoh: str = Form(""),
    db: Session = Depends(get_db),
):
    user = require_perm(request, db, "xodimlar", "edit")
    xodim = crud.get_xodim(db, xodim_id)
    if not xodim:
        return redirect("/xodimlar?msg=Xodim topilmadi&kind=error")
    try:
        data = schemas.XodimUpdate(
            tabel_raqami=tabel_raqami.strip(),
            ism_familiyasi=ism_familiyasi.strip(),
            telefon=telefon.strip() or None,
            bo_lim_kodi=bo_lim_kodi.strip(),
            bo_lim_nomi=bo_lim_nomi.strip(),
            izoh=(izoh or "").strip() or None,
        )
        crud.update_xodim(db, xodim, data, user.id)
    except Exception as e:
        return error_redirect("/xodimlar", e)
    return redirect("/xodimlar?msg=Xodim yangilandi")


@app.post("/xodimlar/{xodim_id}/delete")
def xodim_delete(request: Request, xodim_id: int, db: Session = Depends(get_db)):
    require_perm(request, db, "xodimlar", "delete")
    xodim = crud.get_xodim(db, xodim_id)
    if not xodim:
        return redirect("/xodimlar?msg=Xodim topilmadi&kind=error")
    try:
        crud.delete_xodim(db, xodim)
    except Exception as e:
        return error_redirect("/xodimlar", e)
    return redirect("/xodimlar?msg=Xodim o'chirildi")



# ---------- Qurilmalar ----------
def _maydon_filter(maydon: models.QurilmaMaydon):
    """Qo'shimcha maydon ustuni bo'yicha filtr (sana — jadvaldagi dd.mm.yyyy ko'rinishida)."""
    V, Q = models.QurilmaQiymat, models.Qurilma
    col = V.qiymat
    if maydon.turi == "sana":
        # String turi: SQLite/PostgreSQL'da ||, MySQL'da CONCAT() bo'lib chiqadi
        def part(start, n):
            return type_coerce(func.substr(V.qiymat, start, n), String)
        col = part(9, 2) + "." + part(6, 2) + "." + part(1, 4)

    def build(v):
        sub = select(V.qurilma_id).where(V.maydon_id == maydon.id, col.ilike(like_pattern(v), escape="\\"))
        return Q.id.in_(sub)
    return build


def _qurilma_query(db: Session, translate, as_rows: bool = False, maydonlar: list | None = None):
    """Qurilmalar ro'yxati so'rovi + ustun filtrlari (sahifa va Excel eksport uchun umumiy).

    maydonlar — qo'shimcha maydonlar: ularning filtrlari oddiy ustunlardan keyin keladi.
    as_rows=True da oxirgi ustun — qurilma ID si (qo'shimcha qiymatlarni olish uchun).
    """
    Q = models.Qurilma
    u_upd, u_cr = aliased(models.User), aliased(models.User)
    vaqt = func.coalesce(Q.updated_at, Q.created_at)
    operator = func.coalesce(u_upd.login, u_cr.login)
    cols = (Q.inventar_raqami, Q.turi, Q.modeli, Q.seria_raqami, Q.berilgan_sana, Q.status, vaqt, operator, Q.id)
    query = (
        (db.query(*cols).select_from(Q) if as_rows else db.query(Q))
        .outerjoin(u_upd, Q.updated_by == u_upd.id)
        .outerjoin(u_cr, Q.created_by == u_cr.id)
        .order_by(vaqt.desc(), Q.inventar_raqami)
    )
    # Ustunlar: inventar, turi, modeli, seria, berilgan sana, status, vaqt, foydalanuvchi
    filters = [
        text_filter(Q.inventar_raqami),
        text_filter(Q.turi),
        text_filter(Q.modeli),
        text_filter(Q.seria_raqami),
        datetime_filter(Q.berilgan_sana, "%d.%m.%Y"),
        status_filter(Q.status, models.QURILMA_STATUS_LABELS, translate),
        datetime_filter(vaqt),
        text_filter(operator),
    ] + [_maydon_filter(m) for m in (maydonlar or [])]
    return query, filters


@app.get("/qurilmalar", response_class=HTMLResponse)
def qurilmalar_page(request: Request, db: Session = Depends(get_db)):
    require_perm(request, db, "qurilmalar", "view")
    Q = models.Qurilma
    _ = make_translator(get_lang(request))
    maydonlar = crud.get_maydonlar(db)
    query, filters = _qurilma_query(db, _, maydonlar=maydonlar)
    pg = paginate(request, query, filters)
    qurilmalar = pg.items
    qiymatlar = crud.qiymatlar_map(db, [q.id for q in qurilmalar])
    # Autocomplete uchun bazadagi mavjud qurilma turlari
    turlar = [r[0] for r in db.query(Q.turi).distinct().order_by(Q.turi).all()]
    # Autocomplete uchun mavjud modellar (har bir model uchun eng so'nggi qurilma turi) — bitta so'rov
    last_ids = db.query(func.max(Q.id)).group_by(Q.modeli).subquery()
    modellar = [
        {"modeli": m, "turi": t}
        for m, t in db.query(Q.modeli, Q.turi).filter(Q.id.in_(select(last_ids))).order_by(Q.id.desc()).all()
    ]
    return templates.TemplateResponse(
        request,
        "qurilmalar.html",
        context(
            request,
            qurilmalar=qurilmalar,
            pg=pg,
            maydonlar=maydonlar,
            qiymatlar=qiymatlar,
            turlar_json=json.dumps(sorted(set(turlar) | set(models.DEVICE_TYPES)), ensure_ascii=False),
            modellar_json=json.dumps(modellar, ensure_ascii=False),
            msg=request.query_params.get("msg"),
        ),
    )


def _form_qiymatlar(form, maydonlar: list) -> dict:
    """Formadagi m_<id> maydonlaridan qo'shimcha qiymatlar. Noto'g'ri bo'lsa ValueError (tayyor xabar)."""
    out = {}
    for m in maydonlar:
        key = f"m_{m.id}"
        if key not in form:
            continue
        raw = str(form.get(key) or "")
        try:
            out[m.id] = crud.maydon_qiymat_normalize(m, raw)
        except ValueError as e:
            raise ValueError(str(e).replace("{0}", m.nomi).replace("{1}", raw.strip()))
    return out


@app.post("/qurilmalar/create")
async def qurilma_create(
    request: Request,
    turi: str = Form(...),
    modeli: str = Form(...),
    seria_raqami: str = Form(...),
    inventar_raqami: str = Form(...),
    berilgan_sana: str = Form(""),
    db: Session = Depends(get_db),
):
    user = require_perm(request, db, "qurilmalar", "add")
    try:
        qiymatlar = _form_qiymatlar(await request.form(), crud.get_maydonlar(db))
    except ValueError as e:
        return error_redirect("/qurilmalar", e)
    # Sana bo'sh yoki noto'g'ri bo'lsa — bugungi sana
    try:
        sana = date.fromisoformat(berilgan_sana.strip()) if berilgan_sana.strip() else date.today()
    except ValueError:
        sana = date.today()
    try:
        data = schemas.QurilmaCreate(
            turi=turi.strip(),
            modeli=modeli.strip(),
            seria_raqami=seria_raqami.strip(),
            inventar_raqami=inventar_raqami.strip(),
            berilgan_sana=sana,
        )
        crud.create_qurilma(db, data, user.id, qiymatlar=qiymatlar)
    except Exception as e:
        return error_redirect("/qurilmalar", e)
    return redirect("/qurilmalar?msg=Qurilma qo'shildi")


@app.post("/qurilmalar/{qurilma_id}/update")
async def qurilma_update(
    request: Request,
    qurilma_id: int,
    turi: str = Form(...),
    modeli: str = Form(...),
    seria_raqami: str = Form(...),
    inventar_raqami: str = Form(...),
    berilgan_sana: str = Form(""),
    db: Session = Depends(get_db),
):
    user = require_perm(request, db, "qurilmalar", "edit")
    qurilma = crud.get_qurilma(db, qurilma_id)
    if not qurilma:
        return redirect("/qurilmalar?msg=Qurilma topilmadi&kind=error")
    try:
        qiymatlar = _form_qiymatlar(await request.form(), crud.get_maydonlar(db))
    except ValueError as e:
        return error_redirect("/qurilmalar", e)
    # Sana bo'sh bo'lsa None (tozalash), noto'g'ri bo'lsa ham None
    try:
        sana = date.fromisoformat(berilgan_sana.strip()) if berilgan_sana.strip() else None
    except ValueError:
        sana = None
    try:
        data = schemas.QurilmaUpdate(
            turi=turi.strip(),
            modeli=modeli.strip(),
            seria_raqami=seria_raqami.strip(),
            inventar_raqami=inventar_raqami.strip(),
            berilgan_sana=sana,
        )
        crud.update_qurilma(db, qurilma, data, user.id, qiymatlar=qiymatlar)
    except Exception as e:
        return error_redirect("/qurilmalar", e)
    return redirect("/qurilmalar?msg=Qurilma yangilandi")


@app.post("/qurilmalar/{qurilma_id}/delete")
def qurilma_delete(request: Request, qurilma_id: int, db: Session = Depends(get_db)):
    require_perm(request, db, "qurilmalar", "delete")
    qurilma = crud.get_qurilma(db, qurilma_id)
    if not qurilma:
        return redirect("/qurilmalar?msg=Qurilma topilmadi&kind=error")
    try:
        crud.delete_qurilma(db, qurilma)
    except Exception as e:
        return error_redirect("/qurilmalar", e)
    return redirect("/qurilmalar?msg=Qurilma o'chirildi")


@app.post("/qurilmalar/{qurilma_id}/hisobdan_chiqarish")
def qurilma_hisobdan_chiqarish(
    request: Request,
    qurilma_id: int,
    next: str = Form(None),
    db: Session = Depends(get_db),
):
    user = require_perm(request, db, "tarix", "add")
    # next: faqat /taqsimot ichidagi yo'llar (xavfsizlik)
    base = next if (next and next.startswith("/taqsimot")) else "/taqsimot"
    qurilma = crud.get_qurilma(db, qurilma_id)
    if not qurilma:
        return redirect(f"{base}?msg=Qurilma topilmadi&kind=error")
    try:
        crud.hisobdan_chiqarish(db, qurilma, user.id)
    except Exception as e:
        return error_redirect(base, e)
    return redirect(f"{base}?msg=Qurilma hisobdan chiqarildi")


@app.post("/qurilmalar/{qurilma_id}/tiklash")
def qurilma_tiklash(
    request: Request,
    qurilma_id: int,
    vaqt: str = Form(...),
    izoh: str = Form(None),
    next: str = Form(None),
    db: Session = Depends(get_db),
):
    """Hisobdan chiqarilgan qurilmani qaytarish (tiklash) — status 'qaytarilgan' bo'ladi."""
    user = require_perm(request, db, "tarix", "add")
    base = next if (next and next.startswith("/taqsimot")) else "/taqsimot"
    qurilma = crud.get_qurilma(db, qurilma_id)
    if not qurilma:
        return redirect(f"{base}?msg=Qurilma topilmadi&kind=error")
    try:
        sana = datetime.fromisoformat(vaqt)
    except ValueError:
        return redirect(f"{base}?msg=Sana vaqt formati noto'g'ri&kind=error")
    try:
        crud.hisobdan_tiklash(db, qurilma, sana, izoh.strip() if izoh else None, user.id)
    except Exception as e:
        return error_redirect(base, e)
    return redirect(f"{base}?msg=Qurilma hisobdan tiklandi va qaytarildi")


# ---------- Taqsimot (Qurilmalar statusi) ----------
def _latest_taqsimot_subquery(db: Session):
    """Har bir qurilmaning eng so'nggi taqsimoti (vaqt, id bo'yicha) — bitta SQL (window funksiya)."""
    T = models.Taqsimot
    ranked = db.query(
        T.id.label("id"),
        T.qurilma_id.label("qurilma_id"),
        func.row_number().over(partition_by=T.qurilma_id, order_by=(T.vaqt.desc(), T.id.desc())).label("rn"),
    ).subquery()
    return db.query(ranked.c.id, ranked.c.qurilma_id).filter(ranked.c.rn == 1).subquery()


def _status_query(db: Session, translate, as_rows: bool = False):
    """Qurilmalar statusi: (qurilma, so'nggi taqsimot) juftliklari + ustun filtrlari.

    as_rows=True — ORM obyektlar o'rniga Excel uchun tayyor ustunlar (tez, katta hajmda).
    """
    Q, T, X = models.Qurilma, models.Taqsimot, models.Xodim
    latest = _latest_taqsimot_subquery(db)
    u_upd, u_cr = aliased(models.User), aliased(models.User)
    operator = func.coalesce(u_upd.login, u_cr.login)
    if as_rows:
        query = db.query(Q.inventar_raqami, Q.turi, Q.modeli, Q.seria_raqami, Q.status,
                         X.ism_familiyasi, X.tabel_raqami, T.vaqt, operator)
    else:
        query = db.query(Q, T)
    query = (
        query
        .select_from(Q)
        .outerjoin(latest, latest.c.qurilma_id == Q.id)
        .outerjoin(T, T.id == latest.c.id)
        .outerjoin(X, X.id == T.xodim_id)
        .outerjoin(u_upd, T.updated_by == u_upd.id)
        .outerjoin(u_cr, T.created_by == u_cr.id)
        # Eng so'nggi faoliyat tepada; taqsimoti yo'q qurilmalar oxirida
        .order_by(T.vaqt.is_(None), T.vaqt.desc(), Q.id.desc())
    )
    if not as_rows:
        query = query.options(
            contains_eager(T.xodim),
            contains_eager(T.updated_by_user.of_type(u_upd)),
            contains_eager(T.created_by_user.of_type(u_cr)),
        )
    xodim_text = text_filter(X.ism_familiyasi, X.tabel_raqami)
    # Ustunlar: inventar, turi, modeli, seria, status, xodim, vaqt, foydalanuvchi
    filters = [
        text_filter(Q.inventar_raqami),
        text_filter(Q.turi),
        text_filter(Q.modeli),
        text_filter(Q.seria_raqami),
        status_filter(Q.status, models.QURILMA_STATUS_LABELS, translate),
        # Xodim faqat "berilgan" qurilmada ko'rsatiladi
        lambda v: and_(Q.status == models.QURILMA_BERILGAN, xodim_text(v)),
        datetime_filter(T.vaqt),
        text_filter(operator),
    ]
    return query, filters


@app.get("/taqsimot", response_class=HTMLResponse)
def taqsimot_page(request: Request, db: Session = Depends(get_db)):
    require_perm(request, db, "taqsimot", "view")
    query, filters = _status_query(db, make_translator(get_lang(request)))
    pg = paginate(request, query, filters)
    return templates.TemplateResponse(
        request,
        "taqsimot.html",
        context(
            request,
            qurilmalar_tarixi=pg.items,
            pg=pg,
            msg=request.query_params.get("msg"),
        ),
    )


def _tarix_query(db: Session, translate, as_rows: bool = False):
    """Qurilmalar tarixi: barcha taqsimot yozuvlari + ustun filtrlari (N+1 siz).

    as_rows=True — ORM obyektlar o'rniga Excel uchun tayyor ustunlar (tez, katta hajmda).
    """
    T, Q, X = models.Taqsimot, models.Qurilma, models.Xodim
    u_upd, u_cr = aliased(models.User), aliased(models.User)
    operator = func.coalesce(u_upd.login, u_cr.login)
    if as_rows:
        query = db.query(Q.inventar_raqami, Q.turi, Q.modeli, Q.seria_raqami, X.ism_familiyasi,
                         X.tabel_raqami, T.vaqt, Q.status, operator, T.izoh).select_from(T)
    else:
        query = db.query(T)
    query = (
        query
        .join(Q, T.qurilma_id == Q.id)
        .outerjoin(X, T.xodim_id == X.id)
        .outerjoin(u_upd, T.updated_by == u_upd.id)
        .outerjoin(u_cr, T.created_by == u_cr.id)
        .order_by(T.vaqt.desc(), T.id.desc())
    )
    if not as_rows:
        query = query.options(
            contains_eager(T.qurilma),
            contains_eager(T.xodim),
            contains_eager(T.updated_by_user.of_type(u_upd)),
            contains_eager(T.created_by_user.of_type(u_cr)),
        )
    # Ustunlar: inventar, turi, modeli, seria, xodim, tabel, vaqt, status, foydalanuvchi, izoh
    filters = [
        text_filter(Q.inventar_raqami),
        text_filter(Q.turi),
        text_filter(Q.modeli),
        text_filter(Q.seria_raqami),
        text_filter(X.ism_familiyasi),
        text_filter(X.tabel_raqami),
        datetime_filter(T.vaqt),
        status_filter(Q.status, models.QURILMA_STATUS_LABELS, translate),
        text_filter(operator),
        text_filter(T.izoh),
    ]
    return query, filters, text_filter(Q.inventar_raqami)


@app.get("/taqsimot/tarix", response_class=HTMLResponse)
def qurilmalar_tarix_page(request: Request, db: Session = Depends(get_db)):
    """Qurilmalar tarixi: barcha taqsimot yozuvlari (1 qurilma bir necha marta ko'rinadi).

    Faqat joriy sahifa yuboriladi. Tanlash oynalaridagi qidiruv /api/... orqali ishlaydi.
    ?q=INV — status sahifasidagi "Tarix" tugmasidan kelganda inventar raqami bo'yicha filtr.
    """
    require_perm(request, db, "tarix", "view")
    query, filters, q_filter = _tarix_query(db, make_translator(get_lang(request)))
    pg = paginate(request, query, filters, q_filter=q_filter)
    return templates.TemplateResponse(
        request,
        "qurilmalar_tarix.html",
        context(
            request,
            yozuvlar=pg.items,
            pg=pg,
            msg=request.query_params.get("msg"),
        ),
    )


# ---------- Tanlash oynalari uchun qidiruv API (autocomplete) ----------
# Ilgari barcha qurilma/xodimlar sahifaga JSON qilib yuborilardi (katta hajmda o'nlab MB).
# Endi brauzer yozilgan matn bo'yicha faqat 10 ta mos yozuvni so'raydi.
_AC_LIMIT = 10


def _qurilma_json(q: models.Qurilma) -> dict:
    return {"id": q.id, "inventar": q.inventar_raqami, "turi": q.turi,
            "modeli": q.modeli, "seria": q.seria_raqami, "status": q.status}


@app.get("/api/qurilmalar")
def api_qurilmalar(request: Request, q: str = "", faol: int = 0, db: Session = Depends(get_db)):
    """Inventar raqami bo'yicha qurilmalar. faol=1 — hisobdan chiqarilganlarsiz."""
    require_perm(request, db, "tarix", "view")
    q = q.strip()
    if not q:
        return []
    Q = models.Qurilma
    query = db.query(Q).filter(Q.inventar_raqami.ilike(like_pattern(q), escape="\\"))
    if faol:
        query = query.filter(Q.status != models.QURILMA_HISOB_CHIQARILGAN)
    return [_qurilma_json(x) for x in query.order_by(Q.inventar_raqami).limit(_AC_LIMIT).all()]


@app.get("/api/xodimlar")
def api_xodimlar(request: Request, q: str = "", db: Session = Depends(get_db)):
    """Tabel raqami bo'yicha xodimlar."""
    require_perm(request, db, "tarix", "view")
    q = q.strip()
    if not q:
        return []
    X = models.Xodim
    rows = (
        db.query(X)
        .filter(X.tabel_raqami.ilike(like_pattern(q), escape="\\"))
        .order_by(X.tabel_raqami)
        .limit(_AC_LIMIT)
        .all()
    )
    return [{"id": x.id, "tabel": x.tabel_raqami, "ism": x.ism_familiyasi,
             "bokod": x.bo_lim_kodi, "bonim": x.bo_lim_nomi} for x in rows]


@app.get("/api/qaytarish")
def api_qaytarish(request: Request, q: str = "", db: Session = Depends(get_db)):
    """Qaytarish uchun: faol taqsimotlar (berilgan qurilma + so'nggi yozuv) va
    hisobdan chiqarilgan qurilmalar (tiklash uchun)."""
    require_perm(request, db, "tarix", "view")
    q = q.strip()
    if not q:
        return []
    Q, T = models.Qurilma, models.Taqsimot
    pat = like_pattern(q)
    out = []
    berilgan = (
        db.query(Q)
        .filter(Q.status == models.QURILMA_BERILGAN, Q.inventar_raqami.ilike(pat, escape="\\"))
        .order_by(Q.inventar_raqami)
        .limit(_AC_LIMIT)
        .all()
    )
    for qur in berilgan:
        tid = db.query(func.max(T.id)).filter(T.qurilma_id == qur.id).scalar()
        t = crud.get_taqsimot(db, tid) if tid else None
        if t and t.xodim:
            out.append({**_qurilma_json(qur), "taqsimot_id": t.id, "qurilma_id": qur.id,
                        "xodim_ism": t.xodim.ism_familiyasi, "xodim_tabel": t.xodim.tabel_raqami})
    hisob = (
        db.query(Q)
        .filter(Q.status == models.QURILMA_HISOB_CHIQARILGAN, Q.inventar_raqami.ilike(pat, escape="\\"))
        .order_by(Q.inventar_raqami)
        .limit(_AC_LIMIT)
        .all()
    )
    for qur in hisob:
        out.append({**_qurilma_json(qur), "taqsimot_id": None, "qurilma_id": qur.id, "tiklash": True})
    return out[:_AC_LIMIT]


@app.post("/taqsimot/berish")
def taqsimot_berish(
    request: Request,
    xodim_id: int = Form(...),
    qurilma_id: int = Form(...),
    vaqt: str = Form(...),
    izoh: str = Form(None),
    next: str = Form(None),
    db: Session = Depends(get_db),
):
    user = require_perm(request, db, "tarix", "add")
    # next: faqat /taqsimot ichidagi yo'llar (xavfsizlik)
    base = next if (next and next.startswith("/taqsimot")) else "/taqsimot"
    try:
        sana = datetime.fromisoformat(vaqt)
    except ValueError:
        return redirect(f"{base}?msg=Sana vaqt formati noto'g'ri&kind=error")
    data = schemas.TaqsimotCreate(
        xodim_id=xodim_id,
        qurilma_id=qurilma_id,
        vaqt=sana,
        izoh=izoh.strip() if izoh else None,
    )
    try:
        t = crud.create_taqsimot(db, data, user.id)
    except Exception as e:
        return error_redirect(base, e)
    # akt= — xabar yonida "Dalolatnomani chop etish" havolasi chiqadi
    return redirect(f"{base}?msg=Qurilma muvaffaqiyatli berildi&akt={t.id}")


@app.post("/taqsimot/{taqsimot_id}/qaytarish")
def taqsimot_qaytarish(
    request: Request,
    taqsimot_id: int,
    vaqt: str = Form(...),
    izoh: str = Form(None),
    next: str = Form(None),
    db: Session = Depends(get_db),
):
    user = require_perm(request, db, "tarix", "add")
    # next: faqat /taqsimot ichidagi yo'llar (xavfsizlik)
    base = next if (next and next.startswith("/taqsimot")) else "/taqsimot"
    taqsimot = crud.get_taqsimot(db, taqsimot_id)
    if not taqsimot:
        return redirect(f"{base}?msg=Taqsimot topilmadi&kind=error")
    try:
        sana = datetime.fromisoformat(vaqt)
    except ValueError:
        return redirect(f"{base}?msg=Sana vaqt formati noto'g'ri&kind=error")
    data = schemas.TaqsimotQaytarish(
        vaqt=sana,
        izoh=izoh.strip() if izoh else None,
    )
    try:
        crud.qaytarish(db, taqsimot, data, user.id)
    except Exception as e:
        return error_redirect(base, e)
    return redirect(f"{base}?msg=Qurilma qaytarildi&akt={taqsimot.id}")


@app.post("/taqsimot/{taqsimot_id}/edit")
def taqsimot_edit(
    request: Request,
    taqsimot_id: int,
    qurilma_id: int = Form(None),
    xodim_id: int = Form(None),
    vaqt: str = Form(None),
    izoh: str = Form(None),
    status: str = Form(None),
    next: str = Form(None),
    db: Session = Depends(get_db),
):
    """Tarix yozuvini to'liq tahrirlash (qurilma / xodim / vaqt / izoh / status)."""
    user = require_perm(request, db, "tarix", "edit")
    base = next if (next and next.startswith("/taqsimot")) else "/taqsimot/tarix"
    taqsimot = crud.get_taqsimot(db, taqsimot_id)
    if not taqsimot:
        return redirect(f"{base}?msg=Taqsimot topilmadi&kind=error")
    sana = None
    if vaqt:
        try:
            sana = datetime.fromisoformat(vaqt)
        except ValueError:
            return redirect(f"{base}?msg=Sana vaqt formati noto'g'ri&kind=error")
    data = schemas.TaqsimotEdit(
        qurilma_id=qurilma_id,
        xodim_id=xodim_id,
        vaqt=sana,
        izoh=izoh.strip() if izoh else None,
        status=status,
    )
    try:
        crud.update_taqsimot(db, taqsimot, data, user.id)
    except Exception as e:
        return error_redirect(base, e)
    return redirect(f"{base}?msg=Tarix yozuvi tahrirlandi")


@app.post("/taqsimot/{taqsimot_id}/delete")
def taqsimot_delete(
    request: Request,
    taqsimot_id: int,
    next: str = Form(None),
    db: Session = Depends(get_db),
):
    """Tarix yozuvini o'chirish (faqat eng so'nggisi bo'lmagan yozuvlar)."""
    user = require_perm(request, db, "tarix", "delete")
    base = next if (next and next.startswith("/taqsimot")) else "/taqsimot/tarix"
    taqsimot = crud.get_taqsimot(db, taqsimot_id)
    if not taqsimot:
        return redirect(f"{base}?msg=Taqsimot topilmadi&kind=error")
    try:
        crud.delete_taqsimot(db, taqsimot, user.id)
    except Exception as e:
        return error_redirect(base, e)
    return redirect(f"{base}?msg=Tarix yozuvi o'chirildi")


# ---------- Dalolatnoma (qabul qilish-topshirish akti) va QR yorliqlar ----------
_LOCAL_HOSTS = ("localhost", "127.0.0.1", "::1", "0.0.0.0")


def _tizim_manzili(request: Request, soz: dict) -> str:
    """QR kodlardagi manzil: sozlamadagi "Tizim manzili" yoki joriy so'rov manzili."""
    u = (soz.get("tizim_manzili") or "").strip().rstrip("/")
    return u or str(request.base_url).rstrip("/")


def _is_local_url(url: str) -> bool:
    from urllib.parse import urlparse
    host = (urlparse(url).hostname or "").lower()
    return host in _LOCAL_HOSTS or host.startswith("127.")


def _qr_svg(data: str) -> Markup:
    """QR kod (SVG, o'lchami CSS bilan beriladi). Xato tuzatish darajasi M (~15%)."""
    import segno
    # micro=False: qisqa matn (masalan, inventar raqami) uchun segno Micro QR tanlaydi — uni ko'p telefon va
    # skanerlar o'qimaydi, shuning uchun doim oddiy QR
    svg = segno.make(data, error="m", micro=False).svg_inline(border=2, omitsize=True, svgclass="qr", lineclass=None)
    return Markup(svg)


def _qurilma_qr_url(base: str, qurilma: models.Qurilma) -> str:
    return f"{base}/q/{qurilma.id}"


def _render_dalolatnoma(request: Request, db: Session, amal: str, xodim: models.Xodim,
                        yozuvlar: list, sana, raqam: str, back: str):
    soz = crud.get_sozlamalar(db)
    return templates.TemplateResponse(
        request,
        "dalolatnoma.html",
        context(
            request,
            amal=amal,
            xodim=xodim,
            yozuvlar=yozuvlar,
            sana=sana,
            raqam=raqam,
            soz=soz,
            back=back,
        ),
    )


@app.get("/taqsimot/{taqsimot_id}/dalolatnoma", response_class=HTMLResponse)
def taqsimot_dalolatnoma(request: Request, taqsimot_id: int, db: Session = Depends(get_db)):
    """Bitta tarix yozuvi bo'yicha dalolatnoma: berish (topshirish) yoki qaytarish (qabul qilish)."""
    require_perm(request, db, "tarix", "view")
    t = crud.get_taqsimot(db, taqsimot_id)
    if not t:
        return redirect("/taqsimot/tarix?msg=Taqsimot topilmadi&kind=error")
    amal = crud.taqsimot_amali(db, t)
    if amal is None:
        return redirect("/taqsimot/tarix?msg=Bu yozuvga xodim biriktirilmagan — dalolatnoma tuzilmaydi&kind=error")
    # Qo'lda tanlash: ?tur=berish|qaytarish (masalan, qaytarilgan qurilmaning berish aktini qayta chiqarish)
    tur = request.query_params.get("tur")
    if tur in ("berish", "qaytarish"):
        amal = tur
    return _render_dalolatnoma(request, db, amal, t.xodim, [t], t.vaqt, str(t.id),
                               back=_safe_next(request.query_params.get("back")) or "/taqsimot/tarix")


@app.get("/xodimlar/{xodim_id}/dalolatnoma", response_class=HTMLResponse)
def xodim_dalolatnoma(request: Request, xodim_id: int, db: Session = Depends(get_db)):
    """Xodimda hozir turgan barcha qurilmalar bo'yicha bitta dalolatnoma."""
    require_perm(request, db, "xodimlar", "view")
    xodim = crud.get_xodim(db, xodim_id)
    if not xodim:
        return redirect("/xodimlar?msg=Xodim topilmadi&kind=error")
    yozuvlar = crud.xodimdagi_qurilmalar(db, xodim_id)
    if not yozuvlar:
        return redirect("/xodimlar?msg=Bu xodimda hozir qurilma yo'q&kind=error")
    return _render_dalolatnoma(request, db, "berish", xodim, yozuvlar, datetime.now(), "",
                               back="/xodimlar")


@app.get("/q/{qurilma_id}", response_class=HTMLResponse)
def qurilma_karta(request: Request, qurilma_id: int, db: Session = Depends(get_db)):
    """Qurilma kartasi — QR yorliq skanerlanganda ochiladi (telefon uchun moslashgan)."""
    user = current_user(request, db)
    if user is None:
        raise HTTPException(status_code=401, detail="Avval tizimga kiring")
    account_gate(db, user)
    inv_edit = crud.user_has_perm(db, user, "inventarizatsiya", "edit")
    if not inv_edit and not any(crud.user_has_perm(db, user, p, "view") for p in ("qurilmalar", "taqsimot", "tarix")):
        raise HTTPException(status_code=403, detail="Ruxsat yo'q")
    q = crud.get_qurilma(db, qurilma_id)
    if not q:
        raise HTTPException(status_code=404, detail="Qurilma topilmadi")
    T = models.Taqsimot
    tarix = (
        db.query(T).filter(T.qurilma_id == q.id)
        .options(joinedload(T.xodim), joinedload(T.created_by_user), joinedload(T.updated_by_user))
        .order_by(T.vaqt.desc(), T.id.desc()).limit(20).all()
    )
    jami = db.query(func.count(T.id)).filter(T.qurilma_id == q.id).scalar() or 0
    faol = None
    if q.status == models.QURILMA_BERILGAN:
        last_id = db.query(func.max(T.id)).filter(T.qurilma_id == q.id).scalar()
        faol = next((t for t in tarix if t.id == last_id), None) or (crud.get_taqsimot(db, last_id) if last_id else None)
    inv = inventar.ochiq(db) if inv_edit else None
    if inv is not None and not inventar.can_scan(db, user, inv):
        inv = None
    inv_qator = inventar.qator_of(db, inv.id, q.id) if inv else None
    return templates.TemplateResponse(
        request,
        "qurilma_karta.html",
        context(request, q=q, tarix=tarix, jami=jami, faol=faol, inv=inv, inv_qator=inv_qator,
                msg=request.query_params.get("msg"),
                maydonlar=crud.get_maydonlar(db), qv=crud.qiymatlar_map(db, [q.id]).get(q.id, {}),
                qr=_qr_svg(_qurilma_qr_url(_tizim_manzili(request, crud.get_sozlamalar(db)), q))),
    )


@app.get("/qurilmalar/yorliqlar", response_class=HTMLResponse)
def qurilmalar_yorliqlar(request: Request, ids: str = "", db: Session = Depends(get_db)):
    """QR yorliqlarni chop etish: ?ids=1,2,3 yoki qurilmalar sahifasidagi filtrlar (f0, f1, ...)."""
    require_perm(request, db, "qurilmalar", "view")
    LIMIT = 1000
    Q = models.Qurilma
    if ids.strip():
        id_list = [int(x) for x in re.split(r"[,\s]+", ids.strip()) if x.isdigit()][:LIMIT]
        found = {q.id: q for q in db.query(Q).filter(Q.id.in_(id_list)).all()} if id_list else {}
        items = [found[i] for i in id_list if i in found]
        jami = len(items)
    else:
        query, filters = _qurilma_query(db, make_translator(get_lang(request)), maydonlar=crud.get_maydonlar(db))
        query = _apply_column_filters(request, query, filters).order_by(None).order_by(Q.inventar_raqami)
        jami = query.count()
        items = query.limit(LIMIT).all()
    soz = crud.get_sozlamalar(db)
    base = _tizim_manzili(request, soz)
    # Ikki QR: katta — tizim havolasi (telefon kartani ochadi), kichik "INV" — faqat inventar raqami (boshqa tizimlar uchun)
    labels = [(q, _qr_svg(_qurilma_qr_url(base, q)), _qr_svg(q.inventar_raqami)) for q in items]
    return templates.TemplateResponse(
        request,
        "yorliqlar.html",
        context(request, labels=labels, jami=jami, limit=LIMIT, soz=soz, base=base,
                local_warn=_is_local_url(base)),
    )


# ---------- Tizim sozlamalari (admin) ----------
@app.get("/admin/sozlamalar", response_class=HTMLResponse)
def admin_sozlamalar(request: Request, db: Session = Depends(get_db)):
    require_admin(request, db)
    return templates.TemplateResponse(
        request,
        "admin_sozlamalar.html",
        context(request, soz=crud.get_sozlamalar(db), joriy_manzil=str(request.base_url).rstrip("/"),
                turlar=crud.qurilma_turlari_stat(db), maydonlar=crud.get_maydonlar(db),
                maydon_turlari=models.MAYDON_TURLARI, msg=request.query_params.get("msg")),
    )


@app.post("/admin/sozlamalar")
async def admin_sozlamalar_save(request: Request, db: Session = Depends(get_db)):
    require_admin(request, db)
    form = await request.form()
    values = {k: str(form.get(k) or "") for k in models.ORG_SOZLAMALAR}
    url = values["tizim_manzili"].strip().rstrip("/")
    if url and not re.match(r"^https?://[^\s/]+(:\d+)?(/[^\s]*)?$", url):
        return redirect("/admin/sozlamalar?msg=Tizim manzili http:// yoki https:// bilan boshlanishi kerak&kind=error")
    values["tizim_manzili"] = url
    crud.set_sozlamalar(db, values)
    return redirect("/admin/sozlamalar?msg=Sozlamalar saqlandi")


# ---------- Active Directory / LDAP sozlamalari ----------
@app.post("/admin/sozlamalar/ldap")
async def admin_ldap_save(request: Request, db: Session = Depends(get_db)):
    """LDAP sozlamalarini saqlash yoki (action=test) saqlamasdan tekshirish."""
    from urllib.parse import quote
    from . import ldap_auth

    require_admin(request, db)
    form = await request.form()
    old = crud.get_sozlamalar(db)
    checkboxes = {"ldap_yoqilgan", "ldap_starttls", "ldap_sert_tekshir", "ldap_avto"}
    values = {}
    for k in models.LDAP_SOZLAMALAR:
        if k in checkboxes:
            values[k] = "1" if form.get(k) else ""
        else:
            values[k] = str(form.get(k) or "").strip()
    values["ldap_rejim"] = "ldap" if values["ldap_rejim"] == "ldap" else "ad"
    # Parol maydoni bo'sh qoldirilsa — eskisi saqlanadi (sahifada ko'rsatilmaydi)
    if not values["ldap_bind_parol"] and not form.get("ldap_bind_parol_tozala"):
        values["ldap_bind_parol"] = old.get("ldap_bind_parol", "")
    _ = make_translator(get_lang(request))
    if form.get("action") == "test":
        ok, key, args = ldap_auth.test_connection(values, str(form.get("test_login") or "").strip(),
                                                  str(form.get("test_parol") or ""))
        msg = _(key, *args)
        return redirect(f"/admin/sozlamalar?msg={quote(msg, safe='')}{'' if ok else '&kind=error'}#ldap")
    if values["ldap_yoqilgan"] == "1":
        if not values["ldap_server"]:
            return redirect("/admin/sozlamalar?msg=" + quote(_("LDAP server manzili kiritilmagan"), safe="") + "&kind=error#ldap")
        if values["ldap_rejim"] == "ad" and not values["ldap_domen"]:
            return redirect("/admin/sozlamalar?msg=" + quote(_("AD domeni kiritilmagan"), safe="") + "&kind=error#ldap")
        if values["ldap_rejim"] == "ldap" and not values["ldap_base_dn"]:
            return redirect("/admin/sozlamalar?msg=" + quote(_("Qidiruv bazasi (Base DN) kiritilmagan"), safe="") + "&kind=error#ldap")
    if values["ldap_filtr"] and "{login}" not in values["ldap_filtr"]:
        return redirect("/admin/sozlamalar?msg=" + quote(_("Foydalanuvchi filtrida {login} bo'lishi kerak"), safe="") + "&kind=error#ldap")
    crud.set_sozlamalar(db, values)
    return redirect("/admin/sozlamalar?msg=Sozlamalar saqlandi#ldap")


# ---------- Xavfsizlik sozlamalari ----------
@app.post("/admin/sozlamalar/xavfsizlik")
async def admin_xavfsizlik_save(request: Request, db: Session = Depends(get_db)):
    require_admin(request, db)
    form = await request.form()

    def num(key, lo, hi, default):
        try:
            return str(max(lo, min(hi, int(str(form.get(key) or default)))))
        except ValueError:
            return str(default)

    mode = str(form.get("ikki_bosqich") or "")
    values = {
        "parol_min_uzunlik": num("parol_min_uzunlik", 4, 64, 8),
        "parol_harf_raqam": "1" if form.get("parol_harf_raqam") else "",
        "parol_katta_kichik": "1" if form.get("parol_katta_kichik") else "",
        "parol_belgi": "1" if form.get("parol_belgi") else "",
        "parol_muddat_kun": num("parol_muddat_kun", 0, 3650, 0),
        "parol_kuchsiz_almashtir": "1" if form.get("parol_kuchsiz_almashtir") else "",
        "ikki_bosqich": mode if mode in ("admin", "hamma") else "",
    }
    crud.set_sozlamalar(db, values)
    return redirect("/admin/sozlamalar?msg=Sozlamalar saqlandi#xavfsizlik")


# ---------- Logotip ----------
_LOGO_TYPES = {b"\x89PNG\r\n\x1a\n": ("png", "image/png"), b"\xff\xd8\xff": ("jpg", "image/jpeg"),
               b"RIFF": ("webp", "image/webp"), b"GIF8": ("gif", "image/gif")}
_LOGO_MAX = 1024 * 1024


def _logo_path(name: str) -> str:
    from .database import DATA_DIR
    return os.path.join(DATA_DIR, os.path.basename(name))


@app.get("/logo")
def logo(db: Session = Depends(get_db)):
    """Tashkilot logotipi (login sahifasida ham kerak — shuning uchun ochiq)."""
    from fastapi.responses import FileResponse, Response
    row = db.get(models.Sozlama, "logo")
    name = row.qiymat if row else ""
    path = _logo_path(name) if name else ""
    if not name or not os.path.exists(path):
        return Response(status_code=404)
    media = next((m for ext, m in _LOGO_TYPES.values() if name.endswith("." + ext)), "application/octet-stream")
    return FileResponse(path, media_type=media, headers={"Cache-Control": "public, max-age=86400",
                                                         "X-Content-Type-Options": "nosniff"})


@app.post("/admin/sozlamalar/logo")
async def admin_logo_upload(request: Request, fayl: UploadFile = File(None), db: Session = Depends(get_db)):
    require_admin(request, db)
    data = await fayl.read(_LOGO_MAX + 1) if fayl is not None else b""
    if not data:
        return redirect("/admin/sozlamalar?msg=Fayl tanlanmagan&kind=error")
    if len(data) > _LOGO_MAX:
        return redirect("/admin/sozlamalar?msg=Logotip fayli 1 MB dan katta bo'lmasligi kerak&kind=error")
    kind = next((v for sig, v in _LOGO_TYPES.items() if data.startswith(sig)), None)
    if kind is None or (kind[0] == "webp" and data[8:12] != b"WEBP"):
        return redirect("/admin/sozlamalar?msg=Logotip PNG, JPG, WEBP yoki GIF rasm bo'lishi kerak&kind=error")
    import time as _time
    old = crud.get_sozlamalar(db).get("logo")
    name = f"logo-{int(_time.time())}.{kind[0]}"
    with open(_logo_path(name), "wb") as f:
        f.write(data)
    crud.set_sozlamalar(db, {"logo": name})
    if old and old != name:
        try:
            os.remove(_logo_path(old))
        except OSError:
            pass
    return redirect("/admin/sozlamalar?msg=Logotip saqlandi")


@app.post("/admin/sozlamalar/logo/delete")
def admin_logo_delete(request: Request, db: Session = Depends(get_db)):
    require_admin(request, db)
    old = crud.get_sozlamalar(db).get("logo")
    crud.set_sozlamalar(db, {"logo": ""})
    if old:
        try:
            os.remove(_logo_path(old))
        except OSError:
            pass
    return redirect("/admin/sozlamalar?msg=Logotip o'chirildi")


# ---------- Qurilma turlari ----------
@app.post("/admin/turlar/rename")
def admin_turi_rename(request: Request, eski: str = Form(...), yangi: str = Form(...), db: Session = Depends(get_db)):
    require_admin(request, db)
    yangi = yangi.strip()
    if not yangi:
        return redirect("/admin/sozlamalar?msg=Yangi nom bo'sh bo'lmasligi kerak&kind=error#turlar")
    if len(yangi) > 50:
        return redirect("/admin/sozlamalar?msg=Nom juda uzun (ko'pi bilan 50 belgi)&kind=error#turlar")
    n = crud.qurilma_turini_ozgartirish(db, eski, yangi)
    if n:
        audit.log_commit(db, "ozgartirish", "qurilma_turi", None, f"{eski} → {yangi}",
                         {"nomi": [eski, yangi], "soni": [None, n]})
    from urllib.parse import quote
    return redirect("/admin/sozlamalar?msg=" + quote(f"Turi o'zgartirildi: {n} ta qurilma", safe="") + "#turlar")


# ---------- Qo'shimcha maydonlar ----------
_STANDART_USTUNLAR = {"inventar raqami", "turi", "modeli", "seria raqami", "berilgan sana", "status",
                      "vaqt", "foydalanuvchi"}


def _maydon_form_check(db: Session, nomi: str, turi: str, exclude_id: int | None = None) -> str | None:
    if not nomi:
        return "Maydon nomi bo'sh bo'lmasligi kerak"
    if len(nomi) > 100:
        return "Nom juda uzun (ko'pi bilan 100 belgi)"
    if turi not in models.MAYDON_TURLARI:
        return "Noto'g'ri maydon turi"
    if nomi.lower() in _STANDART_USTUNLAR:
        return "Bu nom standart ustun nomi bilan bir xil"
    M = models.QurilmaMaydon
    q = db.query(M).filter(func.lower(M.nomi) == nomi.lower())
    if exclude_id is not None:
        q = q.filter(M.id != exclude_id)
    if q.first():
        return "Bu nomdagi maydon allaqachon bor"
    return None


def _err_redirect(msg: str, anchor: str = ""):
    from urllib.parse import quote
    return redirect(f"/admin/sozlamalar?msg={quote(msg, safe='')}&kind=error{anchor}")


@app.post("/admin/maydonlar/create")
def admin_maydon_create(request: Request, nomi: str = Form(...), turi: str = Form("matn"), db: Session = Depends(get_db)):
    require_admin(request, db)
    nomi = nomi.strip()
    err = _maydon_form_check(db, nomi, turi)
    if err:
        return _err_redirect(err, "#maydonlar")
    M = models.QurilmaMaydon
    tartib = (db.query(func.max(M.tartib)).scalar() or 0) + 1
    db.add(M(nomi=nomi, turi=turi, tartib=tartib))
    db.commit()
    return redirect("/admin/sozlamalar?msg=Maydon qo'shildi#maydonlar")


@app.post("/admin/maydonlar/{maydon_id}/update")
def admin_maydon_update(request: Request, maydon_id: int, nomi: str = Form(...), tartib: int = Form(0),
                        db: Session = Depends(get_db)):
    require_admin(request, db)
    m = db.get(models.QurilmaMaydon, maydon_id)
    if not m:
        return _err_redirect("Maydon topilmadi", "#maydonlar")
    nomi = nomi.strip()
    err = _maydon_form_check(db, nomi, m.turi, exclude_id=m.id)
    if err:
        return _err_redirect(err, "#maydonlar")
    m.nomi, m.tartib = nomi, tartib
    db.commit()
    return redirect("/admin/sozlamalar?msg=Maydon yangilandi#maydonlar")


@app.post("/admin/maydonlar/{maydon_id}/delete")
def admin_maydon_delete(request: Request, maydon_id: int, db: Session = Depends(get_db)):
    require_admin(request, db)
    m = db.get(models.QurilmaMaydon, maydon_id)
    if m:
        db.delete(m)  # qiymatlari ham o'chadi (cascade)
        db.commit()
    return redirect("/admin/sozlamalar?msg=Maydon o'chirildi#maydonlar")


# ---------- Excel export (Qurilmalar statusi va tarixi) ----------
def _apply_column_filters(request: Request, query, filters, q_filter=None):
    """Sahifadagi ustun filtrlarini (f0, f1, ..., q) eksport so'roviga ham qo'llash."""
    params = request.query_params
    for i, build in enumerate(filters):
        v = (params.get(f"f{i}") or "").strip()
        if v and build is not None:
            query = query.filter(build(v))
    q = (params.get("q") or "").strip()
    if q and q_filter is not None:
        query = query.filter(q_filter(q))
    return query


def _excel_response(data: bytes, filename: str):
    """Tayyor .xlsx baytlarini yuklab olish javobi sifatida qaytarish."""
    from fastapi.responses import Response

    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


def _fmt_vaqt(v) -> str:
    return v.strftime("%d.%m.%Y %H:%M:%S") if v else ""


@app.get("/taqsimot/excel")
def taqsimot_excel(request: Request, db: Session = Depends(get_db)):
    """Qurilmalar statusi -> Excel (har bir qurilma uchun eng so'nggi holat)."""
    require_perm(request, db, "taqsimot", "view")
    _ = make_translator(get_lang(request))
    # Bitta SQL, ORM obyektlarsiz (tayyor ustunlar). Sahifadagi filtrlar (f0, f1, ...) qo'llanadi.
    query, filters = _status_query(db, _, as_rows=True)
    data = _apply_column_filters(request, query, filters).all()
    labels = {k: _(v) for k, v in models.QURILMA_STATUS_LABELS.items()}
    headers = ["Inventar raqami", "Turi", "Modeli", "Seria raqami", "Status",
               "Xodim", "Tabel raqami", "Vaqt", "Foydalanuvchi"]
    rows = (
        (inv, turi, modeli, seria, labels.get(status, status), ism or "", tabel or "", _fmt_vaqt(vaqt), op or "")
        for inv, turi, modeli, seria, status, ism, tabel, vaqt, op in data
    )
    # Tez yozuvchi (openpyxl'dan bir necha barobar tez) — katta hajmda muhim
    data = build_xlsx(_("Qurilmalar statusi"), [_(h) for h in headers], rows)
    return _excel_response(data, "qurilmalar_statusi.xlsx")


@app.get("/taqsimot/tarix/excel")
def taqsimot_tarix_excel(request: Request, db: Session = Depends(get_db)):
    """Qurilmalar tarixi -> Excel (barcha taqsimot yozuvlari)."""
    require_perm(request, db, "tarix", "view")
    _ = make_translator(get_lang(request))
    # Bitta SQL, ORM obyektlarsiz (tayyor ustunlar) — 100 000 qatorda ham tez
    query, filters, q_filter = _tarix_query(db, _, as_rows=True)
    data = _apply_column_filters(request, query, filters, q_filter).all()
    labels = {k: _(v) for k, v in models.QURILMA_STATUS_LABELS.items()}
    headers = ["Inventar raqami", "Turi", "Modeli", "Seria raqami", "Xodim",
               "Tabel raqami", "Vaqt", "Status", "Foydalanuvchi", "Izoh"]
    izoh_cache = {}

    def izoh_tr(v):
        # Izohlar ko'p takrorlanadi ("Hisobdan chiqarildi" va h.k.) — tarjimani keshlaymiz
        if not v:
            return ""
        if v not in izoh_cache:
            izoh_cache[v] = _(v)
        return izoh_cache[v]

    rows = (
        (inv, turi, modeli, seria, ism or "", tabel or "", _fmt_vaqt(vaqt),
         labels.get(status, status), op or "", izoh_tr(izoh))
        for inv, turi, modeli, seria, ism, tabel, vaqt, status, op, izoh in data
    )
    data = build_xlsx(_("Qurilmalar tarixi"), [_(h) for h in headers], rows)
    return _excel_response(data, "qurilmalar_tarixi.xlsx")


# ---------- Excel: eksport, shablon va import ----------
# Import qoidalari (app/excel_io.py): sarlavha nomlari UZ/RU/EN, avval hamma qator tekshiriladi,
# bitta xato bo'lsa ham hech narsa yozilmaydi.
_IMPORT_MAX_ERRORS_SHOWN = 10


def _fmt_sana(v) -> str:
    return v.strftime("%d.%m.%Y") if v else ""


def _template_xlsx(title: str, headers: list, required: set, translate) -> bytes:
    """Bo'sh shablon: sarlavhalar joriy tilda, majburiylari "*" bilan."""
    return build_xlsx(title, [translate(h) + (" *" if h in required else "") for h in headers], [])


def _upload_bytes(file) -> bytes:
    if file is None or not getattr(file, "filename", ""):
        return b""
    return file.file.read(excel_io.MAX_BYTES + 1)


def _import_response(request: Request, db: Session, base: str, run):
    """Importni bajaradi va natijani (yoki xatolar ro'yxatini) foydalanuvchi tilida qaytaradi."""
    from urllib.parse import quote

    _ = make_translator(get_lang(request))
    try:
        with audit.suppressed(db):
            msg = run(_)
        obyekt = {"/xodimlar": "xodim", "/admin": "foydalanuvchi"}.get(base, "qurilma")
        nomi = {"/taqsimot/tarix": "Qurilmalar tarixi"}.get(base)
        audit.log_commit(db, "import", obyekt, None, nomi or msg.split("\n")[0], {"natija": [None, msg[:500]]})
        return redirect(f"{base}?msg={quote(msg, safe='')}")
    except excel_io.ImportFailed as e:
        db.rollback()
        lines = []
        for row_no, key, args in e.errors[:_IMPORT_MAX_ERRORS_SHOWN]:
            # Argumentlardagi ustun nomlari ("Tabel raqami" va h.k.) ham tarjima qilinadi;
            # foydalanuvchi qiymatlari lug'atda yo'q, shuning uchun o'zgarishsiz qoladi
            args = tuple(_(a) if isinstance(a, str) else a for a in args)
            text_ = _(key, *args)
            lines.append(_("{0}-qator", row_no) + ": " + text_ if row_no else text_)
        if len(e.errors) > _IMPORT_MAX_ERRORS_SHOWN:
            lines.append(_("… va yana {0} ta xato", len(e.errors) - _IMPORT_MAX_ERRORS_SHOWN))
        head = _("Import bekor qilindi — hech narsa o'zgartirilmadi. Xatolar soni: {0}", len(e.errors))
        msg = head + "\n" + "\n".join(lines)
        return redirect(f"{base}?msg={quote(msg, safe='')}&kind=error")
    except Exception as e:  # kutilmagan xato (masalan, baza cheklovi) — hech narsa saqlanmaydi
        db.rollback()
        msg = _("Import bekor qilindi — hech narsa o'zgartirilmadi. Xatolar soni: {0}", 1) + "\n" + str(e)[:300]
        return redirect(f"{base}?msg={quote(msg, safe='')}&kind=error")


# --- Xodimlar ---
_XODIM_HEADERS = ["Tabel raqami", "Ism familiyasi", "Telefon raqam", "Bo'lim kodi", "Bo'lim nomi", "Izoh"]
_XODIM_REQUIRED = {"Tabel raqami", "Ism familiyasi", "Bo'lim kodi", "Bo'lim nomi"}


@app.get("/xodimlar/excel")
def xodimlar_excel(request: Request, db: Session = Depends(get_db)):
    """Xodimlar -> Excel (sahifadagi filtrlar bilan). Shu faylni tahrirlab qayta import qilish mumkin."""
    require_perm(request, db, "xodimlar", "view")
    _ = make_translator(get_lang(request))
    query, filters = _xodim_query(db, as_rows=True)
    data = _apply_column_filters(request, query, filters).all()
    rows = ((t, i, tel or "", k, n, izoh or "", _fmt_vaqt(v), op or "") for t, i, tel, k, n, izoh, v, op in data)
    headers = [_(h) for h in _XODIM_HEADERS + ["Vaqt", "Foydalanuvchi"]]
    return _excel_response(build_xlsx(_("Xodimlar"), headers, rows), "xodimlar.xlsx")


@app.get("/xodimlar/shablon")
def xodimlar_shablon(request: Request, db: Session = Depends(get_db)):
    require_perm(request, db, "xodimlar", "add")
    _ = make_translator(get_lang(request))
    return _excel_response(_template_xlsx(_("Xodimlar"), _XODIM_HEADERS, _XODIM_REQUIRED, _), "xodimlar_shablon.xlsx")


@app.post("/xodimlar/import")
def xodimlar_import(request: Request, file: UploadFile = File(None), db: Session = Depends(get_db)):
    """Exceldan xodimlar: yangi tabel raqami — qo'shiladi, mavjudi — yangilanadi (tahrirlash huquqi bilan)."""
    user = require_perm(request, db, "xodimlar", "add")
    can_edit = crud.user_has_perm(db, user, "xodimlar", "edit")
    data = _upload_bytes(file)

    def run(_):
        added, updated = excel_io.import_xodimlar(db, data, user.id, can_edit)
        return _("Import tugadi: {0} ta qo'shildi, {1} ta yangilandi", added, updated)
    return _import_response(request, db, "/xodimlar", run)


# --- Qurilmalar ---
_QURILMA_HEADERS = ["Inventar raqami", "Turi", "Modeli", "Seria raqami", "Berilgan sana"]
_QURILMA_REQUIRED = {"Inventar raqami", "Turi", "Modeli", "Seria raqami"}


@app.get("/qurilmalar/excel")
def qurilmalar_excel(request: Request, db: Session = Depends(get_db)):
    require_perm(request, db, "qurilmalar", "view")
    _ = make_translator(get_lang(request))
    maydonlar = crud.get_maydonlar(db)
    query, filters = _qurilma_query(db, _, as_rows=True, maydonlar=maydonlar)
    data = _apply_column_filters(request, query, filters).all()
    labels = {k: _(v) for k, v in models.QURILMA_STATUS_LABELS.items()}
    qmap = crud.qiymatlar_map(db, [r[-1] for r in data]) if maydonlar else {}

    def extra(qid):
        vals = qmap.get(qid, {})
        return tuple(crud.maydon_qiymat_korinish(m.turi, vals.get(m.id)) for m in maydonlar)
    rows = ((inv, turi, modeli, seria, _fmt_sana(sana), labels.get(st, st), _fmt_vaqt(v), op or "") + extra(qid)
            for inv, turi, modeli, seria, sana, st, v, op, qid in data)
    headers = [_(h) for h in _QURILMA_HEADERS + ["Status", "Vaqt", "Foydalanuvchi"]] + [m.nomi for m in maydonlar]
    return _excel_response(build_xlsx(_("Qurilmalar"), headers, rows), "qurilmalar.xlsx")


@app.get("/qurilmalar/shablon")
def qurilmalar_shablon(request: Request, db: Session = Depends(get_db)):
    require_perm(request, db, "qurilmalar", "add")
    _ = make_translator(get_lang(request))
    headers = _QURILMA_HEADERS + [m.nomi for m in crud.get_maydonlar(db)]
    return _excel_response(_template_xlsx(_("Qurilmalar"), headers, _QURILMA_REQUIRED, _), "qurilmalar_shablon.xlsx")


@app.post("/qurilmalar/import")
def qurilmalar_import(request: Request, file: UploadFile = File(None), db: Session = Depends(get_db)):
    """Exceldan qurilmalar: yangi inventar raqami — qo'shiladi, mavjudi — yangilanadi. Status o'zgarmaydi."""
    user = require_perm(request, db, "qurilmalar", "add")
    can_edit = crud.user_has_perm(db, user, "qurilmalar", "edit")
    data = _upload_bytes(file)

    def run(_):
        added, updated = excel_io.import_qurilmalar(db, data, user.id, can_edit)
        return _("Import tugadi: {0} ta qo'shildi, {1} ta yangilandi", added, updated)
    return _import_response(request, db, "/qurilmalar", run)


# --- Qurilmalar tarixi (faqat import; eksport — /taqsimot/tarix/excel) ---
_TARIX_HEADERS = ["Inventar raqami", "Amal", "Tabel raqami", "Vaqt", "Izoh"]
_TARIX_REQUIRED = {"Inventar raqami", "Amal", "Vaqt"}


@app.get("/taqsimot/tarix/shablon")
def tarix_shablon(request: Request, db: Session = Depends(get_db)):
    require_perm(request, db, "tarix", "add")
    _ = make_translator(get_lang(request))
    return _excel_response(_template_xlsx(_("Qurilmalar tarixi"), _TARIX_HEADERS, _TARIX_REQUIRED, _), "tarix_shablon.xlsx")


@app.post("/taqsimot/tarix/import")
def tarix_import(request: Request, file: UploadFile = File(None), db: Session = Depends(get_db)):
    """Exceldan berish / qaytarish / hisobdan chiqarish amallari (vaqt tartibida bajariladi)."""
    user = require_perm(request, db, "tarix", "add")
    data = _upload_bytes(file)

    def run(_):
        done = excel_io.import_tarix(db, data, user.id)
        return _("Import tugadi: {0} ta amal bajarildi", done)
    return _import_response(request, db, "/taqsimot/tarix", run)


# --- Foydalanuvchilar (admin) ---
_USER_HEADERS = ["Login", "Parol", "Ism familiyasi", "Tabel raqami", "Telefon", "Rol", "Izoh"]
_USER_REQUIRED = {"Login"}


@app.get("/admin/users/excel")
def admin_users_excel(request: Request, db: Session = Depends(get_db)):
    """Foydalanuvchilar -> Excel. Parollar (va ularning xeshlari) hech qachon eksport qilinmaydi."""
    require_admin(request, db)
    _ = make_translator(get_lang(request))
    rows = (
        (u.login, u.full_name or "", u.tabel_raqami or "", u.telefon or "",
         _("Admin") if u.role == "admin" else _("User"),
         _("Bloklangan") if u.is_active is False else _("Faol"), u.izoh or "")
        for u in crud.get_users(db)
    )
    headers = [_(h) for h in ["Login", "Ism familiyasi", "Tabel raqami", "Telefon", "Rol", "Holat", "Izoh"]]
    return _excel_response(build_xlsx(_("Foydalanuvchilar"), headers, rows), "foydalanuvchilar.xlsx")


@app.get("/admin/users/shablon")
def admin_users_shablon(request: Request, db: Session = Depends(get_db)):
    require_admin(request, db)
    _ = make_translator(get_lang(request))
    return _excel_response(_template_xlsx(_("Foydalanuvchilar"), _USER_HEADERS, _USER_REQUIRED, _), "foydalanuvchilar_shablon.xlsx")


@app.post("/admin/users/import")
def admin_users_import(request: Request, file: UploadFile = File(None), db: Session = Depends(get_db)):
    """Exceldan foydalanuvchilar: yangi login — qo'shiladi (parol majburiy), mavjudi — yangilanadi."""
    admin = require_admin(request, db)
    data = _upload_bytes(file)

    def run(_):
        added, updated = excel_io.import_users(db, data, admin)
        return _("Import tugadi: {0} ta qo'shildi, {1} ta yangilandi", added, updated)
    return _import_response(request, db, "/admin", run)


# ---------- Admin panel ----------
@app.get("/admin", response_class=HTMLResponse)
def admin_page(request: Request, db: Session = Depends(get_db)):
    admin = require_admin(request, db)
    users = crud.get_users(db)
    # Har bir foydalanuvchi uchun huquqlar soni
    user_info = []
    for u in users:
        pmap = crud.get_permissions_map(db, u.id)
        count = sum(
            1
            for page in pmap.values()
            for v in page.values()
            if v
        )
        user_info.append((u, count))
    return templates.TemplateResponse(
        request,
        "admin.html",
        context(
            request,
            user_info=user_info,
            current_admin_id=admin.id,
            msg=request.query_params.get("msg"),
            parol_talab=security.policy_hint(crud.get_sozlamalar(db), make_translator(get_lang(request))),
            parol_min=security.policy(crud.get_sozlamalar(db))["min"],
        ),
    )


@app.post("/admin/users/create")
def admin_user_create(
    request: Request,
    login: str = Form(...),
    password: str = Form(""),
    full_name: str = Form(""),
    tabel_raqami: str = Form(""),
    telefon: str = Form(""),
    izoh: str = Form(""),
    role: str = Form("user"),
    auth_source: str = Form("local"),
    parol_almashtirish: str = Form(""),
    db: Session = Depends(get_db),
):
    admin = require_admin(request, db)
    auth_source = "ldap" if auth_source == "ldap" else "local"
    if auth_source == "local":
        errors = security.check_password(password, crud.get_sozlamalar(db), login.strip())
        if errors:
            return _admin_error(request, errors[0][0], *errors[0][1])
    try:
        data = schemas.UserCreate(
            login=login.strip(), password=password if auth_source == "local" else "ldap-user",
            full_name=full_name.strip(), role=role,
            tabel_raqami=tabel_raqami.strip() or None,
            telefon=telefon.strip() or None,
            izoh=izoh.strip() or None,
        )
        user = crud.create_user(db, data, admin.id, auth_source=auth_source)
        if auth_source == "local" and parol_almashtirish:
            user.parol_almashtirish = True
            db.commit()
    except Exception as e:
        return error_redirect("/admin", e)
    return redirect("/admin?msg=Foydalanuvchi qo'shildi")


def _admin_error(request: Request, msg: str, *args):
    from urllib.parse import quote
    return redirect("/admin?msg=" + quote(make_translator(get_lang(request))(msg, *args), safe="") + "&kind=error")


@app.post("/admin/users/{user_id}/update")
def admin_user_update(
    request: Request,
    user_id: int,
    login: str = Form(None),
    full_name: str = Form(""),
    tabel_raqami: str = Form(""),
    telefon: str = Form(""),
    izoh: str = Form(""),
    role: str = Form("user"),
    auth_source: str = Form(None),
    db: Session = Depends(get_db),
):
    admin = require_admin(request, db)
    user = crud.get_user_by_id(db, user_id)
    if not user:
        return redirect("/admin?msg=Foydalanuvchi topilmadi&kind=error")
    # O'zini o'zi user'ga tushira olmaydi (admin qulflanib qolishdan himoya)
    if user.id == admin.id and role != "admin":
        return redirect("/admin?msg=O'z rolingizni o'zgartira olmaysiz&kind=error")
    new_source = auth_source if auth_source in ("local", "ldap") else user.auth_source
    if user.id == admin.id and new_source != user.auth_source:
        return redirect("/admin?msg=O'z kirish manbangizni o'zgartira olmaysiz&kind=error")
    try:
        # login yuborilmasa (eski forma) — o'zgarishsiz qoladi
        # Ixtiyoriy maydonlar: bo'sh qoldirilsa — tozalanadi (NULL)
        data = schemas.UserUpdate(
            login=login.strip() if login is not None else None,
            full_name=full_name.strip(),
            role=role,
            tabel_raqami=(tabel_raqami or "").strip() or None,
            telefon=(telefon or "").strip() or None,
            izoh=(izoh or "").strip() or None,
        )
        crud.update_user(db, user, data, admin.id)
        if new_source != user.auth_source:
            user.auth_source = new_source
            # LDAP'ga o'tganda mahalliy parol bekor qilinadi; mahalliyga qaytganda parolni admin o'rnatadi
            user.password_hash = crud.LDAP_PASSWORD_HASH
            db.commit()
            if new_source == "local":
                return redirect("/admin?msg=Foydalanuvchi yangilandi. Endi unga yangi parol o'rnating")
    except Exception as e:
        return error_redirect("/admin", e)
    return redirect("/admin?msg=Foydalanuvchi yangilandi")


@app.post("/admin/users/{user_id}/delete")
def admin_user_delete(request: Request, user_id: int, db: Session = Depends(get_db)):
    admin = require_admin(request, db)
    user = crud.get_user_by_id(db, user_id)
    if not user:
        return redirect("/admin?msg=Foydalanuvchi topilmadi&kind=error")
    if user.id == admin.id:
        return redirect("/admin?msg=O'zingizni o'chira olmaysiz&kind=error")
    if user.role == "admin" and crud.count_admins(db) <= 1:
        return redirect("/admin?msg=Yagona adminni o'chira olmaysiz&kind=error")
    crud.delete_user(db, user)
    return redirect("/admin?msg=Foydalanuvchi o'chirildi")


@app.post("/admin/users/{user_id}/toggle_active")
def admin_user_toggle_active(request: Request, user_id: int, db: Session = Depends(get_db)):
    """Foydalanuvchini bloklash / qayta faollashtirish.

    Bloklangan foydalanuvchi tizimga kira olmaydi, ochiq sessiyasi ham darhol to'xtaydi.
    Admin o'zini va oxirgi faol adminni bloklay olmaydi.
    """
    admin = require_admin(request, db)
    user = crud.get_user_by_id(db, user_id)
    if not user:
        return redirect("/admin?msg=Foydalanuvchi topilmadi&kind=error")
    activate = user.is_active is False
    if not activate:
        if user.id == admin.id:
            return redirect("/admin?msg=O'z hisobingizni bloklay olmaysiz&kind=error")
        if user.role == "admin":
            U = models.User
            active_admins = db.query(U).filter(U.role == "admin", (U.is_active.is_(None)) | (U.is_active.is_(True))).count()
            if active_admins <= 1:
                return redirect("/admin?msg=Oxirgi faol adminni bloklay olmaysiz&kind=error")
    user.is_active = activate
    user.updated_by = admin.id
    db.commit()
    return redirect("/admin?msg=" + ("Foydalanuvchi faollashtirildi" if activate else "Foydalanuvchi bloklandi"))


@app.post("/admin/users/{user_id}/reset_password")
def admin_user_reset_password(
    request: Request, user_id: int, password: str = Form(...), parol_almashtirish: str = Form(""),
    db: Session = Depends(get_db)
):
    admin = require_admin(request, db)
    user = crud.get_user_by_id(db, user_id)
    if not user:
        return redirect("/admin?msg=Foydalanuvchi topilmadi&kind=error")
    if user.auth_source == "ldap":
        return redirect("/admin?msg=Active Directory foydalanuvchisining paroli domenda o'zgartiriladi&kind=error")
    errors = security.check_password(password, crud.get_sozlamalar(db), user.login)
    if errors:
        return _admin_error(request, errors[0][0], *errors[0][1])
    # Foydalanuvchining ochiq sessiyalari yopiladi; o'z parolini yangilagan admin tizimda qoladi
    crud.reset_password(db, user, password, must_change=bool(parol_almashtirish) and user.id != admin.id)
    if user.id == admin.id:
        return _renew_session(request, user, "/admin?msg=Parol yangilandi")
    return redirect("/admin?msg=Parol yangilandi")


@app.post("/admin/users/{user_id}/reset_2fa")
def admin_user_reset_2fa(request: Request, user_id: int, db: Session = Depends(get_db)):
    """Telefon yo'qolganda: ikki bosqichli kirishni bekor qilish (foydalanuvchi qaytadan sozlaydi)."""
    admin = require_admin(request, db)
    user = crud.get_user_by_id(db, user_id)
    if not user:
        return redirect("/admin?msg=Foydalanuvchi topilmadi&kind=error")
    if user.id == admin.id:
        return redirect("/admin?msg=O'zingiznikini profil sahifasida o'zgartiring&kind=error")
    user.totp_secret = user.totp_oxirgi = user.zaxira_kodlar = None
    user.sessiya_versiya = (user.sessiya_versiya or 0) + 1
    user.updated_by = admin.id
    db.commit()
    return redirect("/admin?msg=Ikki bosqichli kirish bekor qilindi")


@app.get("/admin/permissions", response_class=HTMLResponse)
def admin_permissions_page(
    request: Request, user_id: int = None, db: Session = Depends(get_db)
):
    require_admin(request, db)
    users = crud.get_users(db)
    target = crud.get_user_by_id(db, user_id) if user_id else None
    pmap = crud.get_permissions_map(db, target.id) if target else {}
    return templates.TemplateResponse(
        request,
        "admin_permissions.html",
        context(
            request,
            users=users,
            target=target,
            pmap=pmap,
            perm_pages=models.PERM_PAGES,
            perm_actions=models.PERM_ACTIONS,
            page_actions=models.PAGE_ACTIONS,
            page_labels=models.PAGE_LABELS,
            action_labels=models.ACTION_LABELS,
            action_label=models.action_label,
        ),
    )


@app.post("/admin/permissions/save")
async def admin_permissions_save(request: Request, db: Session = Depends(get_db)):
    require_admin(request, db)
    form = await request.form()
    try:
        user_id = int(form.get("user_id", 0))
    except ValueError:
        user_id = 0
    target = crud.get_user_by_id(db, user_id)
    if not target:
        return redirect("/admin?msg=Foydalanuvchi topilmadi&kind=error")
    for page in models.PERM_PAGES:
        values = {}
        for action in models.PERM_ACTIONS:
            key = f"perm_{page}_{action}"
            values[action] = form.get(key) == "on" and action in models.PAGE_ACTIONS[page]
        crud.set_user_page_permissions(
            db, user_id, page,
            view=values["view"], add=values["add"],
            edit=values["edit"], delete=values["delete"],
        )
    return redirect(f"/admin/permissions?user_id={user_id}&msg=Huquqlar saqlandi")


# ---------- Admin: Ma'lumotlar bazasini boshqarish (phpMyAdmin usulida) ----------
def _db_metadata():
    """Bazadagi barcha jadvallarni aks ettirish (reflect)."""
    md = MetaData()
    md.reflect(bind=engine)
    return md


def _db_get_table(table: str):
    """Jadval nomini tekshirib, Core Table obyekti qaytaradi (yo'q bo'lsa None)."""
    md = _db_metadata()
    if table in md.tables and not table.startswith("sqlite_"):
        return md.tables[table]
    return None


def _fmt_db_value(v):
    """Baza qiymatini ko'rish uchun matnga aylantirish (None bo'lsa None qaytaradi)."""
    if v is None:
        return None
    if isinstance(v, bool):
        return "1" if v else "0"
    if isinstance(v, datetime):
        return v.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(v, date):
        return v.strftime("%Y-%m-%d")
    if isinstance(v, (bytes, bytearray)):
        return v.decode("utf-8", "replace")
    return str(v)


def _parse_db_value(raw, col_type):
    """Form qiymatini ustun turiga moslab o'qish (bo'sh -> None/NULL)."""
    raw = (raw or "").strip()
    if isinstance(col_type, Boolean):
        if raw == "":
            return None
        return raw in ("1", "on", "true", "True")
    if isinstance(col_type, Integer):
        if raw == "":
            return None
        try:
            return int(raw)
        except ValueError:
            return None
    if isinstance(col_type, Float):
        if raw == "":
            return None
        try:
            return float(raw)
        except ValueError:
            return None
    if isinstance(col_type, DateTime):
        if raw == "":
            return None
        try:
            return datetime.fromisoformat(raw)
        except ValueError:
            return None
    if isinstance(col_type, Date):
        if raw == "":
            return None
        try:
            return date.fromisoformat(raw)
        except ValueError:
            return None
    return raw if raw != "" else None


@app.get("/admin/database", response_class=HTMLResponse)
def admin_database_overview(request: Request, db: Session = Depends(get_db)):
    """Ma'lumotlar bazasi: barcha jadvallar ro'yxati."""
    require_admin(request, db)
    md = _db_metadata()
    order = ["users", "permissions", "xodimlar", "qurilmalar", "taqsimotlar"]
    tables = []
    for name in md.tables:
        if name.startswith("sqlite_"):
            continue
        t = md.tables[name]
        count = db.execute(select(func.count()).select_from(t)).scalar()
        tables.append({"name": name, "count": count, "columns": len(t.columns)})
    tables.sort(key=lambda x: order.index(x["name"]) if x["name"] in order else 999)
    return templates.TemplateResponse(
        request, "admin_database.html",
        context(request, tables=tables, db_label=database_label(), msg=request.query_params.get("msg")),
    )


@app.get("/admin/database/table/{table}", response_class=HTMLResponse)
def admin_database_browse(request: Request, table: str, db: Session = Depends(get_db)):
    """Jadval qatorlarini ko'rish."""
    require_admin(request, db)
    t = _db_get_table(table)
    if t is None:
        return redirect("/admin/database?msg=Jadval topilmadi&kind=error")
    columns = [c.name for c in t.columns]
    pk_cols = [c.name for c in t.primary_key.columns]
    # Server tomonda sahifalash + umumiy qidiruv (?q=) — katta jadvallar ham tez ochiladi
    stmt = select(t)
    q = (request.query_params.get("q") or "").strip()
    if q:
        stmt = stmt.where(any_column_filter(t)(q))
    total_all = db.execute(select(func.count()).select_from(t)).scalar()
    total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar() if q else total_all
    try:
        per = min(max(int(request.query_params.get("per", 25)), 1), 200)
    except ValueError:
        per = 25
    pages = max(1, -(-total // per))
    try:
        page = min(max(int(request.query_params.get("page", 1)), 1), pages)
    except ValueError:
        page = 1
    order = [t.c[pk_cols[0]].desc()] if pk_cols else []
    rows = db.execute(stmt.order_by(*order).offset((page - 1) * per).limit(per)).fetchall()
    row_data = []
    for row in rows:
        d = dict(zip(columns, row))
        pk_val = d.get(pk_cols[0]) if pk_cols else None
        row_data.append({"pk": pk_val, "cells": [_fmt_db_value(v) for v in row]})
    pg = Page(items=row_data, total=total, page=page, per=per, pages=pages)
    return templates.TemplateResponse(
        request, "admin_database_table.html",
        context(request, table_name=table, columns=columns, pk_cols=pk_cols,
                row_data=row_data, total=total_all, pg=pg, msg=request.query_params.get("msg")),
    )


@app.get("/admin/database/table/{table}/structure", response_class=HTMLResponse)
def admin_database_structure(request: Request, table: str, db: Session = Depends(get_db)):
    """Jadval tuzilishi (ustunlar)."""
    require_admin(request, db)
    t = _db_get_table(table)
    if t is None:
        return redirect("/admin/database?msg=Jadval topilmadi&kind=error")
    insp = inspect(engine)
    cols = insp.get_columns(table)
    pk = insp.get_pk_constraint(table)
    fk = insp.get_foreign_keys(table)
    pk_set = set(pk.get("constrained_columns", []))
    fk_map = {}
    for f in fk:
        for c, r in zip(f["constrained_columns"], f["referred_columns"]):
            fk_map[c] = f"{f['referred_table']}.{r}"
    col_list = []
    for c in cols:
        col_list.append({
            "name": c["name"],
            "type": str(c["type"]),
            "nullable": c["nullable"],
            "default": c.get("default"),
            "pk": c["name"] in pk_set,
            "fk": fk_map.get(c["name"]),
        })
    count = db.execute(select(func.count()).select_from(t)).scalar()
    return templates.TemplateResponse(
        request, "admin_database_structure.html",
        context(request, table_name=table, columns=col_list, row_count=count),
    )


@app.get("/admin/database/sql", response_class=HTMLResponse)
def admin_database_sql_get(request: Request, db: Session = Depends(get_db)):
    """SQL so'rovlarini ishlatish sahifasi."""
    require_admin(request, db)
    return templates.TemplateResponse(
        request, "admin_database_sql.html",
        context(request, result=None, error=None, columns=None, rows=[],
                affected=None, query=""),
    )


# Xavfli (DDL / bazani o'zgartiruvchi) SQL kalit so'zlari — bajarishdan oldin
# tasdiq talab qiladi (phpMyAdmin kabi). Maqsad: tasodifiy yoki xato DDL
# (DROP/ALTER/CREATE/PRAGMA...) bajarilishining oldini olish.
_DANGEROUS_SQL_KEYWORDS = (
    "drop", "alter", "create", "truncate", "pragma", "vacuum", "reindex", "attach", "detach",
)


def _is_dangerous_sql(sql: str) -> bool:
    """SQL so'rovida xavfli (DDL va boshqa) kalit so'z borligini tekshiradi."""
    sql_lower = sql.lower()
    for kw in _DANGEROUS_SQL_KEYWORDS:
        if re.search(rf"\b{kw}\b", sql_lower):
            return True
    return False


@app.post("/admin/database/sql")
def admin_database_sql_post(
    request: Request,
    query: str = Form(""),
    confirm: str = Form(""),
    db: Session = Depends(get_db),
):
    """SQL so'rovini bajarish (SELECT/INSERT/UPDATE/DELETE/DDL)."""
    require_admin(request, db)
    query = (query or "").strip()
    if not query:
        return redirect("/admin/database/sql?msg=So'rov bo'sh&kind=error")
    sql = query.rstrip(";").strip()

    # Xavfli (DDL) so'rovlar bajarishdan oldin tasdiq talab qiladi
    if _is_dangerous_sql(sql) and confirm != "1":
        return templates.TemplateResponse(
            request, "admin_database_sql.html",
            context(request, result=None, error=None, columns=None, rows=[],
                    affected=None, query=query, needs_confirm=True),
        )

    try:
        with engine.begin() as conn:
            result = conn.execute(text(sql))
            if result.returns_rows:
                columns = list(result.keys())
                rows = [[_fmt_db_value(v) for v in row] for row in result.fetchmany(1000)]
                affected = None
            else:
                columns = None
                rows = []
                affected = result.rowcount
        if columns is None:
            audit.log_commit(db, "sql", "baza", None, sql[:300], {"qatorlar": [None, affected]})
    except Exception as e:
        return templates.TemplateResponse(
            request, "admin_database_sql.html",
            context(request, result=None, error=str(e), columns=None, rows=[],
                    affected=None, query=query),
        )
    return templates.TemplateResponse(
        request, "admin_database_sql.html",
        context(request, result=True, error=None, columns=columns, rows=rows,
                affected=affected, query=query),
    )


@app.get("/admin/database/table/{table}/row/{row_id}/edit", response_class=HTMLResponse)
def admin_database_edit_get(request: Request, table: str, row_id: int, db: Session = Depends(get_db)):
    """Qatorni tahrirlash formasi."""
    require_admin(request, db)
    t = _db_get_table(table)
    if t is None:
        return redirect("/admin/database?msg=Jadval topilmadi&kind=error")
    pk_cols = [c.name for c in t.primary_key.columns]
    if not pk_cols:
        return redirect(f"/admin/database/table/{table}?msg=Jadvalda boshli kalit (PK) yo'q&kind=error")
    pk_col = pk_cols[0]
    row = db.execute(select(t).where(t.c[pk_col] == row_id)).fetchone()
    if not row:
        return redirect(f"/admin/database/table/{table}?msg=Qator topilmadi&kind=error")
    columns = [c.name for c in t.columns]
    row_dict = dict(zip(columns, row))
    insp = inspect(engine)
    col_types = {c["name"]: c["type"] for c in insp.get_columns(table)}
    col_meta = []
    for c in t.columns:
        col_meta.append({
            "name": c.name,
            "type": str(col_types[c.name]),
            "nullable": c.nullable,
            "is_pk": c.name in pk_cols,
        })
    return templates.TemplateResponse(
        request, "admin_database_edit.html",
        context(request, table_name=table, row_id=row_id, pk_col=pk_col,
                col_meta=col_meta, row=row_dict, msg=request.query_params.get("msg")),
    )


@app.post("/admin/database/table/{table}/row/{row_id}/update")
async def admin_database_update(request: Request, table: str, row_id: int, db: Session = Depends(get_db)):
    """Qatorni yangilash."""
    require_admin(request, db)
    t = _db_get_table(table)
    if t is None:
        return redirect("/admin/database?msg=Jadval topilmadi&kind=error")
    pk_cols = [c.name for c in t.primary_key.columns]
    if not pk_cols:
        return redirect(f"/admin/database/table/{table}?msg=Jadvalda boshli kalit (PK) yo'q&kind=error")
    pk_col = pk_cols[0]
    insp = inspect(engine)
    col_types = {c["name"]: c["type"] for c in insp.get_columns(table)}
    form = await request.form()
    values = {}
    for c in t.columns:
        if c.name in pk_cols:
            continue
        values[c.name] = _parse_db_value(form.get(c.name, ""), col_types[c.name])
    try:
        old = db.execute(select(t).where(t.c[pk_col] == row_id)).mappings().first() or {}
        changes = {k: [audit._jv(old.get(k)), audit._jv(v)] for k, v in values.items()
                   if old.get(k) != v and not (k == "password_hash")}
        if "password_hash" in values and old.get("password_hash") != values["password_hash"]:
            changes["parol"] = ["•••", "•••"]
        db.execute(update(t).where(t.c[pk_col] == row_id).values(**values))
        if changes:
            audit.log(db, "ozgartirish", "baza", row_id, f"{table} #{row_id}", changes)
        db.commit()
    except Exception:
        db.rollback()
        return redirect(f"/admin/database/table/{table}/row/{row_id}/edit?msg=Xatolik: qator saqlanmadi (qiymatlarni tekshiring)&kind=error")
    return redirect(f"/admin/database/table/{table}?msg=Qator yangilandi")


@app.post("/admin/database/table/{table}/row/{row_id}/delete")
def admin_database_delete(request: Request, table: str, row_id: int, db: Session = Depends(get_db)):
    """Qatorni o'chirish (bog'liq jadvallar uchun cascade)."""
    require_admin(request, db)
    t = _db_get_table(table)
    if t is None:
        return redirect("/admin/database?msg=Jadval topilmadi&kind=error")
    pk_cols = [c.name for c in t.primary_key.columns]
    if not pk_cols:
        return redirect(f"/admin/database/table/{table}?msg=Jadvalda boshli kalit (PK) yo'q&kind=error")
    pk_col = pk_cols[0]
    try:
        # Bog'liq (farzand) qatorlarni avval o'chirish — referensial integrlilik uchun
        if table == "users":
            db.execute(delete(models.Permission).where(models.Permission.user_id == row_id))
        elif table == "xodimlar":
            db.execute(delete(models.Taqsimot).where(models.Taqsimot.xodim_id == row_id))
        elif table == "qurilmalar":
            db.execute(delete(models.Taqsimot).where(models.Taqsimot.qurilma_id == row_id))
        old = db.execute(select(t).where(t.c[pk_col] == row_id)).mappings().first() or {}
        db.execute(delete(t).where(t.c[pk_col] == row_id))
        audit.log(db, "ochirish", "baza", row_id, f"{table} #{row_id}",
                  {k: [audit._jv(v), None] for k, v in old.items() if v is not None and k != "password_hash"})
        db.commit()
    except Exception:
        db.rollback()
        return redirect(f"/admin/database/table/{table}?msg=Xatolik: qator o'chirilmadi (bog'liq ma'lumotlar bor)&kind=error")
    return redirect(f"/admin/database/table/{table}?msg=Qator o'chirildi")



# ---------- Admin: Zaxira nusxalar ----------
def _zaxira_redirect(msg: str, kind: str = "", anchor: str = "") -> RedirectResponse:
    from urllib.parse import quote
    return redirect("/admin/zaxira?msg=" + quote(msg, safe="") + (f"&kind={kind}" if kind else "") + anchor)


def _zaxira_err(request: Request, e: Exception) -> RedirectResponse:
    _ = make_translator(get_lang(request))
    if isinstance(e, backup.BackupError):
        return _zaxira_redirect(_(e.key, *e.args_), "error")
    logging.getLogger("it_hisobot.backup").exception("Zaxira xatosi")
    return _zaxira_redirect(_("Xatolik: {0}", str(e)[:300]), "error")


@app.get("/admin/zaxira", response_class=HTMLResponse)
def admin_zaxira(request: Request, db: Session = Depends(get_db)):
    require_admin(request, db)
    return templates.TemplateResponse(
        request, "admin_zaxira.html",
        context(request, zaxiralar=backup.list_backups(), soz=crud.get_sozlamalar(db), papka=backup.BACKUP_DIR,
                db_label=database_label(), max_mb=backup.MAX_UPLOAD // (1024 * 1024),
                msg=request.query_params.get("msg")),
    )


@app.post("/admin/zaxira/create")
def admin_zaxira_create(request: Request, db: Session = Depends(get_db)):
    require_admin(request, db)
    db.rollback()
    try:
        z = backup.create_backup("manual")
    except Exception as e:  # noqa: BLE001
        return _zaxira_err(request, e)
    audit.log_commit(db, "zaxira", "zaxira", None, z.name)
    _ = make_translator(get_lang(request))
    return _zaxira_redirect(_("Zaxira nusxa olindi: {0}", z.name))


@app.get("/admin/zaxira/{name}/download")
def admin_zaxira_download(request: Request, name: str, db: Session = Depends(get_db)):
    from fastapi.responses import FileResponse

    require_admin(request, db)
    try:
        path = backup.path_of(name)
    except backup.BackupError as e:
        return _zaxira_err(request, e)
    audit.log_commit(db, "zaxira_yuklash", "zaxira", None, name)
    return FileResponse(path, media_type="application/gzip", filename=name)


@app.post("/admin/zaxira/{name}/delete")
def admin_zaxira_delete(request: Request, name: str, db: Session = Depends(get_db)):
    require_admin(request, db)
    try:
        backup.delete_backup(name)
    except Exception as e:  # noqa: BLE001
        return _zaxira_err(request, e)
    audit.log_commit(db, "zaxira_ochirish", "zaxira", None, name)
    return _zaxira_redirect("Zaxira nusxa o'chirildi")


def _restore_and_logout(request: Request, db: Session, data: dict, label: str):
    """Tiklash: joriy holat zaxirasi -> tiklash -> audit -> barcha sessiyalar bekor (qayta kirish)."""
    admin = current_user(request, db)
    actor = (admin.id, admin.login, _client_ip(request))
    db.rollback()  # ochiq tranzaksiya tiklashga xalaqit bermasin
    pre = backup.restore(data)
    counts = backup.summary(data)
    audit.log_commit(db, "zaxira_tiklash", "baza", None, label,
                     {"fayl": [None, label], "zaxira_oldin": [None, pre.name],
                      "qatorlar": [None, sum(v for k, v in counts.items() if k != backup.AUDIT_TABLE)]},
                     actor=actor)
    auth_mod.rotate_secret()
    resp = RedirectResponse("/login?restored=1", status_code=302)
    request.response = resp
    clear_session(request)
    return resp


@app.post("/admin/zaxira/{name}/restore")
def admin_zaxira_restore(request: Request, name: str, tasdiq: str = Form(""), db: Session = Depends(get_db)):
    require_admin(request, db)
    if tasdiq != "1":
        return _zaxira_redirect("Tiklashni tasdiqlang", "error")
    try:
        data = backup.read_backup(backup.path_of(name))
        return _restore_and_logout(request, db, data, name)
    except Exception as e:  # noqa: BLE001
        return _zaxira_err(request, e)


@app.post("/admin/zaxira/upload")
def admin_zaxira_upload(request: Request, fayl: UploadFile = File(None), tasdiq: str = Form(""),
                        db: Session = Depends(get_db)):
    require_admin(request, db)
    if tasdiq != "1":
        return _zaxira_redirect("Tiklashni tasdiqlang", "error", "#yuklash")
    if fayl is None or not fayl.filename:
        return _zaxira_redirect("Fayl tanlanmagan", "error", "#yuklash")
    try:
        raw = fayl.file.read(backup.MAX_UPLOAD + 1)
        data = backup.upload_to_data(raw)
        return _restore_and_logout(request, db, data, os.path.basename(fayl.filename)[:200])
    except Exception as e:  # noqa: BLE001
        return _zaxira_err(request, e)


@app.post("/admin/zaxira/sozlamalar")
async def admin_zaxira_sozlamalar(request: Request, db: Session = Depends(get_db)):
    require_admin(request, db)
    form = await request.form()

    def num(key, lo, hi, default):
        try:
            return str(min(max(int(form.get(key, default)), lo), hi))
        except (TypeError, ValueError):
            return str(default)

    crud.set_sozlamalar(db, {
        "zaxira_avto": "1" if form.get("zaxira_avto") == "1" else "",
        "zaxira_soat": num("zaxira_soat", 0, 23, 2),
        "zaxira_saqlash": num("zaxira_saqlash", 1, 1000, 14),
        "audit_saqlash_kun": num("audit_saqlash_kun", 0, 100000, 0),
    })
    backup.wake()
    return _zaxira_redirect("Sozlamalar saqlandi", anchor="#avto")


# ---------- Admin: Audit jurnali ----------
def _audit_query(db: Session, request: Request, translate):
    A = models.AuditYozuv
    query = db.query(A).order_by(A.vaqt.desc(), A.id.desc())
    # Bitta obyekt tarixi: ?obyekt=qurilma&oid=5
    obyekt = request.query_params.get("obyekt")
    oid = request.query_params.get("oid")
    if obyekt in audit.OBYEKT_LABELS:
        query = query.filter(A.obyekt == obyekt)
        if oid and oid.isdigit():
            query = query.filter(A.obyekt_id == int(oid))
    # Ustunlar tartibi shablondagi bilan bir xil: vaqt, foydalanuvchi, IP, amal, obyekt, nomi, o'zgarishlar
    filters = [
        datetime_filter(A.vaqt),
        text_filter(A.user_login),
        text_filter(A.ip),
        status_filter(A.amal, audit.AMAL_LABELS, translate),
        status_filter(A.obyekt, audit.OBYEKT_LABELS, translate),
        text_filter(A.nomi),
        text_filter(A.ozgarishlar),
    ]
    return query, filters


@app.get("/admin/audit", response_class=HTMLResponse)
def admin_audit(request: Request, db: Session = Depends(get_db)):
    require_admin(request, db)
    _ = make_translator(get_lang(request))
    query, filters = _audit_query(db, request, _)
    pg = paginate(request, query, filters, per_default=25)
    rows = [{"y": y, "changes": audit.changes_list(y.ozgarishlar, _)} for y in pg.items]
    obyekt = request.query_params.get("obyekt")
    oid = request.query_params.get("oid")
    tanlangan = None
    if obyekt in audit.OBYEKT_LABELS and oid and oid.isdigit():
        first = next((r["y"] for r in rows if r["y"].nomi), None)
        tanlangan = f"{_(audit.OBYEKT_LABELS[obyekt])}: {first.nomi if first else '#' + oid}"
    return templates.TemplateResponse(
        request, "admin_audit.html",
        context(request, rows=rows, pg=pg, amal_labels=audit.AMAL_LABELS, obyekt_labels=audit.OBYEKT_LABELS,
                tanlangan=tanlangan),
    )


@app.get("/admin/audit/excel")
def admin_audit_excel(request: Request, db: Session = Depends(get_db)):
    require_admin(request, db)
    _ = make_translator(get_lang(request))
    query, filters = _audit_query(db, request, _)
    items = _apply_column_filters(request, query, filters).limit(200000).all()
    headers = ["Vaqt", "Foydalanuvchi", "IP manzil", "Amal", "Obyekt", "Nomi", "O'zgarishlar"]
    rows = (
        (_fmt_vaqt(y.vaqt), y.user_login or _("Tizim"), y.ip or "", _(audit.AMAL_LABELS.get(y.amal, y.amal)),
         _(audit.OBYEKT_LABELS.get(y.obyekt, y.obyekt)), y.nomi or "",
         "; ".join(f"{f}: {a} → {b}" if f else str(b) for f, a, b in audit.changes_list(y.ozgarishlar, _)))
        for y in items
    )
    data = build_xlsx(_("Audit jurnali"), [_(h) for h in headers], rows)
    return _excel_response(data, "audit_jurnali.xlsx")


# ---------- Inventarizatsiya ----------
def _inv_or_404(db: Session, inv_id: int) -> models.Inventarizatsiya:
    inv = db.get(models.Inventarizatsiya, inv_id)
    if inv is None:
        raise HTTPException(status_code=404, detail="Inventarizatsiya topilmadi")
    return inv


def _require_scan(request: Request, db: Session, inv: models.Inventarizatsiya) -> models.User:
    """Skanerlash huquqi va shu inventarizatsiyaning ishtirokchisi bo'lish (tanlangan bo'lsa)."""
    user = require_perm(request, db, "inventarizatsiya", "edit")
    if not inventar.can_scan(db, user, inv):
        raise HTTPException(status_code=403, detail="Ruxsat yo'q")
    return user


def _inv_redirect(request: Request, path: str, msg: str, error: bool = False, *args):
    from urllib.parse import quote
    text_ = make_translator(get_lang(request))(msg, *args)
    sep = "&" if "?" in path else "?"
    return redirect(f"{path}{sep}msg={quote(text_, safe='')}{'&kind=error' if error else ''}")


@app.get("/inventarizatsiya", response_class=HTMLResponse)
def inventarizatsiya_list(request: Request, db: Session = Depends(get_db)):
    user = require_perm(request, db, "inventarizatsiya", "view")
    I = models.Inventarizatsiya
    invs = db.query(I).options(joinedload(I.created_by_user)).order_by(I.id.desc()).all()
    _ = make_translator(get_lang(request))
    return templates.TemplateResponse(request, "inventarizatsiya.html", context(
        request, invs=invs, stats=inventar.stats(db, [i.id for i in invs]), ochiq=inventar.ochiq(db),
        filtr_text={i.id: inventar.filtr_text(i, _) for i in invs}, turlar=inventar.turlar(db),
        bolimlar=inventar.bolimlar(db), qamrov=inventar.QAMROV, holat_labels=models.INV_HOLAT_LABELS,
        can_add=crud.user_has_perm(db, user, "inventarizatsiya", "add"),
        skanerlovchilar=inventar.skanerlovchilar(db),
        can_scan_ochiq=(lambda o: inventar.can_scan(db, user, o) if o else False)(inventar.ochiq(db)),
        msg=request.query_params.get("msg"), bugun=date.today().strftime("%d.%m.%Y")))


@app.post("/inventarizatsiya/create")
async def inventarizatsiya_create(request: Request, db: Session = Depends(get_db)):
    user = require_perm(request, db, "inventarizatsiya", "add")
    form = await request.form()
    if inventar.ochiq(db) is not None:
        return _inv_redirect(request, "/inventarizatsiya", "Avvalgi inventarizatsiya hali yakunlanmagan", True)
    nomi = str(form.get("nomi") or "").strip()[:150]
    if not nomi:
        return _inv_redirect(request, "/inventarizatsiya", "Nomini kiriting", True)
    qamrov = str(form.get("qamrov") or "hammasi")
    qamrov = qamrov if qamrov in inventar.QAMROV else "hammasi"
    tanlangan = [str(t) for t in form.getlist("turi") if str(t).strip()]
    bolim = str(form.get("bolim") or "").strip() or None
    with audit.suppressed(db):
        inv = inventar.create(db, nomi, str(form.get("izoh") or "").strip()[:2000], tanlangan, bolim, qamrov, user.id)
        inventar.set_ishtirokchilar(db, inv, form.getlist("ishtirokchi"))
    soni = inventar.stats(db, [inv.id])[inv.id]["kutilgan"]
    changes = {"kutilgan": [None, soni], "filtr": [None, inventar.filtr_text(inv, lambda s, *a: s)]}
    ishtirokchi = inventar.ishtirokchi_text(inventar.ishtirokchilar(db, inv.id))
    if ishtirokchi:
        changes["ishtirokchilar"] = [None, ishtirokchi]
    audit.log(db, "qoshish", "inventarizatsiya", inv.id, inv.nomi, changes)
    db.commit()
    return redirect(f"/inventarizatsiya/{inv.id}")


def _inv_query(db: Session, inv: models.Inventarizatsiya, translate):
    R = models.InventarizatsiyaQator
    nat = inventar.natija_expr()
    query = db.query(R).filter(R.inv_id == inv.id).order_by(
        case((nat == "kutilmagan", 0), (nat == "topilmadi", 1), else_=2), R.topildi.desc(), R.inventar_raqami)
    # Ustunlar tartibi shablondagi bilan bir xil
    vaqt, kim_joy = datetime_filter(R.topildi), text_filter(R.topgan, R.joy)
    filters = [
        status_filter(nat, inventar.natija_labels(inv), translate),
        text_filter(R.inventar_raqami, R.turi, R.modeli),       # Qurilma: raqam, turi, modeli
        text_filter(R.seria_raqami),
        text_filter(R.xodim, R.bolim),                           # Kimda edi: xodim va bo'limi
        lambda v: or_(vaqt(v), kim_joy(v)),                      # Topildi: vaqt, kim topdi, joy
    ]
    return query, filters


@app.get("/inventarizatsiya/{inv_id}", response_class=HTMLResponse)
def inventarizatsiya_view(request: Request, inv_id: int, db: Session = Depends(get_db)):
    user = require_perm(request, db, "inventarizatsiya", "view")
    inv = _inv_or_404(db, inv_id)
    _ = make_translator(get_lang(request))
    query, filters = _inv_query(db, inv, _)
    pg = paginate(request, query, filters, per_default=25)
    other = inventar.ochiq(db)
    return templates.TemplateResponse(request, "inventarizatsiya_natija.html", context(
        request, inv=inv, pg=pg, st=inventar.stats(db, [inv.id])[inv.id], natija=inventar.natija,
        natija_labels=inventar.natija_labels(inv), filtr_text=inventar.filtr_text(inv, _),
        can_scan=inventar.can_scan(db, user, inv),
        can_manage=crud.user_has_perm(db, user, "inventarizatsiya", "add"),
        can_delete=crud.user_has_perm(db, user, "inventarizatsiya", "delete"),
        ishtirokchilar=inventar.ishtirokchilar(db, inv.id), skanerlovchilar=inventar.skanerlovchilar(db),
        boshqa_ochiq=other is not None and other.id != inv.id, msg=request.query_params.get("msg")))


@app.post("/inventarizatsiya/{inv_id}/ishtirokchilar")
async def inventarizatsiya_ishtirokchilar(request: Request, inv_id: int, db: Session = Depends(get_db)):
    """Kim skanerlaydi — inventarizatsiya davomida ham o'zgartirish mumkin."""
    require_perm(request, db, "inventarizatsiya", "add")
    inv = _inv_or_404(db, inv_id)
    form = await request.form()
    old = inventar.ishtirokchi_text(inventar.ishtirokchilar(db, inv.id))
    inventar.set_ishtirokchilar(db, inv, form.getlist("ishtirokchi"))
    new = inventar.ishtirokchi_text(inventar.ishtirokchilar(db, inv.id))
    if old != new:
        audit.log(db, "ozgartirish", "inventarizatsiya", inv.id, inv.nomi, {"ishtirokchilar": [old or None, new or None]})
    db.commit()
    return _inv_redirect(request, f"/inventarizatsiya/{inv.id}", "Ishtirokchilar saqlandi")


@app.get("/inventarizatsiya/{inv_id}/excel")
def inventarizatsiya_excel(request: Request, inv_id: int, db: Session = Depends(get_db)):
    require_perm(request, db, "inventarizatsiya", "view")
    inv = _inv_or_404(db, inv_id)
    _ = make_translator(get_lang(request))
    query, filters = _inv_query(db, inv, _)
    items = _apply_column_filters(request, query, filters).limit(200000).all()
    labels = inventar.natija_labels(inv)
    headers = ["Natija", "Inventar raqami", "Turi", "Modeli", "Seria raqami", "Kimda edi", "Bo'lim",
               "Topilgan vaqti", "Kim topdi", "Joy"]
    rows = ((_(labels[inventar.natija(r)]), r.inventar_raqami, r.turi, r.modeli, r.seria_raqami, r.xodim or "",
             r.bolim or "", _fmt_vaqt(r.topildi) if r.topildi else "", r.topgan or "", r.joy or "") for r in items)
    data = build_xlsx(_("Inventarizatsiya"), [_(h) for h in headers], rows)
    return _excel_response(data, f"inventarizatsiya_{inv.id}.xlsx")


@app.get("/inventarizatsiya/{inv_id}/skaner", response_class=HTMLResponse)
def inventarizatsiya_skaner(request: Request, inv_id: int, db: Session = Depends(get_db)):
    inv = _inv_or_404(db, inv_id)
    _require_scan(request, db, inv)
    if inv.holat != models.INV_OCHIQ:
        return redirect(f"/inventarizatsiya/{inv.id}")
    R = models.InventarizatsiyaQator
    oxirgi = (db.query(R).filter(R.inv_id == inv.id, R.topildi.isnot(None))
              .order_by(R.topildi.desc(), R.id.desc()).limit(15).all())
    return templates.TemplateResponse(request, "inventarizatsiya_skaner.html", context(
        request, inv=inv, st=inventar.stats(db, [inv.id])[inv.id], oxirgi=oxirgi, natija=inventar.natija))


def _qator_json(r) -> dict:
    return {"id": r.id, "qurilma_id": r.qurilma_id, "inventar_raqami": r.inventar_raqami, "turi": r.turi,
            "modeli": r.modeli, "seria_raqami": r.seria_raqami, "xodim": r.xodim or "", "bolim": r.bolim or "",
            "topildi": _fmt_vaqt(r.topildi) if r.topildi else "", "topgan": r.topgan or "", "joy": r.joy or "",
            "kutilgan": bool(r.kutilgan)}


def _do_mark(db: Session, inv, qurilma, user, joy):
    from sqlalchemy.exc import IntegrityError
    try:
        nat, r = inventar.mark(db, inv, qurilma, user.login, joy)
        db.commit()
    except IntegrityError:  # ikki kishi bir vaqtda skanerladi
        db.rollback()
        r = inventar.qator_of(db, inv.id, qurilma.id)
        nat = "oldin"
    return nat, r


@app.post("/inventarizatsiya/{inv_id}/skan")
def inventarizatsiya_skan(request: Request, inv_id: int, kod: str = Form(""), joy: str = Form(""),
                          db: Session = Depends(get_db)):
    """Skanerlangan kod (JSON javob — skaner sahifasi uchun)."""
    inv = _inv_or_404(db, inv_id)
    user = _require_scan(request, db, inv)
    _ = make_translator(get_lang(request))
    if inv.holat != models.INV_OCHIQ:
        return JSONResponse({"natija": "yopiq", "xabar": _("Inventarizatsiya yakunlangan")}, status_code=409)
    kod = (kod or "").strip()[:300]
    q = inventar.find_device(db, kod)
    if q is None:
        return JSONResponse({"natija": "nomalum", "xabar": _("Bunday qurilma topilmadi: {0}", kod[:100])})
    nat, r = _do_mark(db, inv, q, user, joy)
    if nat == "oldin":
        xabar = _("Avval belgilangan: {0} ({1})", _fmt_vaqt(r.topildi) if r and r.topildi else "",
                  (r.topgan if r else "") or "—")
    elif nat == "kutilmagan":
        xabar = _("Hisobdan chiqarilgan qurilma topildi — qo'shildi") \
            if q.status == models.QURILMA_HISOB_CHIQARILGAN else _("Ro'yxatda yo'q edi — qo'shildi")
    else:
        xabar = _("Topildi")
    return JSONResponse({"natija": nat, "xabar": xabar, "qator": _qator_json(r) if r else None,
                         "st": inventar.stats(db, [inv.id])[inv.id]})


@app.post("/inventarizatsiya/{inv_id}/belgilash/{qurilma_id}")
def inventarizatsiya_belgilash(request: Request, inv_id: int, qurilma_id: int, joy: str = Form(""),
                               db: Session = Depends(get_db)):
    """Qurilma kartasidagi "Topildi" tugmasi (telefonning oddiy kamerasi bilan QR skanerlanganda)."""
    inv = _inv_or_404(db, inv_id)
    user = _require_scan(request, db, inv)
    q = crud.get_qurilma(db, qurilma_id)
    if q is None:
        raise HTTPException(status_code=404, detail="Qurilma topilmadi")
    if inv.holat != models.INV_OCHIQ:
        return _inv_redirect(request, f"/q/{q.id}", "Inventarizatsiya yakunlangan", True)
    nat, _r = _do_mark(db, inv, q, user, joy)
    msg = {"topildi": "Topildi deb belgilandi", "kutilmagan": "Ro'yxatda yo'q edi — qo'shildi",
           "oldin": "Avval belgilangan"}[nat]
    return _inv_redirect(request, f"/q/{q.id}", msg)


@app.post("/inventarizatsiya/{inv_id}/qator/{qator_id}/bekor")
def inventarizatsiya_bekor(request: Request, inv_id: int, qator_id: int, db: Session = Depends(get_db)):
    """Adashib belgilanganini bekor qilish (ro'yxatda yo'q edi — qator o'chiriladi)."""
    inv = _inv_or_404(db, inv_id)
    _require_scan(request, db, inv)
    r = db.get(models.InventarizatsiyaQator, qator_id)
    back = _safe_next(request.query_params.get("next")) or f"/inventarizatsiya/{inv.id}"
    if r is None or r.inv_id != inv.id:
        return _inv_redirect(request, back, "Yozuv topilmadi", True)
    if inv.holat != models.INV_OCHIQ:
        return _inv_redirect(request, back, "Inventarizatsiya yakunlangan", True)
    if r.kutilgan:
        r.topildi = r.topgan = r.joy = None
    else:
        db.delete(r)
    db.commit()
    return _inv_redirect(request, back, "Belgi bekor qilindi")


@app.post("/inventarizatsiya/{inv_id}/yakunlash")
def inventarizatsiya_yakunlash(request: Request, inv_id: int, db: Session = Depends(get_db)):
    user = require_perm(request, db, "inventarizatsiya", "add")
    inv = _inv_or_404(db, inv_id)
    if inv.holat == models.INV_OCHIQ:
        inv.holat, inv.yakunlangan, inv.updated_by = models.INV_YAKUNLANGAN, datetime.now().replace(microsecond=0), user.id
        st = inventar.stats(db, [inv.id])[inv.id]
        audit.log(db, "inv_yakunlash", "inventarizatsiya", inv.id, inv.nomi,
                  {k: [None, st[k]] for k in ("kutilgan", "topildi", "topilmadi", "kutilmagan")})
        db.commit()
    return _inv_redirect(request, f"/inventarizatsiya/{inv.id}", "Inventarizatsiya yakunlandi")


@app.post("/inventarizatsiya/{inv_id}/ochish")
def inventarizatsiya_ochish(request: Request, inv_id: int, db: Session = Depends(get_db)):
    user = require_perm(request, db, "inventarizatsiya", "add")
    inv = _inv_or_404(db, inv_id)
    other = inventar.ochiq(db)
    if other is not None and other.id != inv.id:
        return _inv_redirect(request, f"/inventarizatsiya/{inv.id}", "Avvalgi inventarizatsiya hali yakunlanmagan", True)
    if inv.holat != models.INV_OCHIQ:
        inv.holat, inv.yakunlangan, inv.updated_by = models.INV_OCHIQ, None, user.id
        audit.log(db, "inv_ochish", "inventarizatsiya", inv.id, inv.nomi)
        db.commit()
    return _inv_redirect(request, f"/inventarizatsiya/{inv.id}", "Inventarizatsiya qayta ochildi")


@app.post("/inventarizatsiya/{inv_id}/delete")
def inventarizatsiya_delete(request: Request, inv_id: int, db: Session = Depends(get_db)):
    require_perm(request, db, "inventarizatsiya", "delete")
    inv = _inv_or_404(db, inv_id)
    st = inventar.stats(db, [inv.id])[inv.id]
    R = models.InventarizatsiyaQator
    nomi = inv.nomi
    db.query(R).filter(R.inv_id == inv.id).delete(synchronize_session=False)
    I = models.InventarizatsiyaIshtirokchi
    db.query(I).filter(I.inv_id == inv.id).delete(synchronize_session=False)
    db.query(models.Inventarizatsiya).filter(models.Inventarizatsiya.id == inv.id).delete(synchronize_session=False)
    audit.log(db, "ochirish", "inventarizatsiya", inv_id, nomi, {k: [st[k], None] for k in ("kutilgan", "topildi")})
    db.commit()
    return _inv_redirect(request, "/inventarizatsiya", "Inventarizatsiya o'chirildi")
