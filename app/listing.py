"""Server tomonda paginatsiya va ustun filtrlari.

Jadvallar endi barcha yozuvlarni brauzerga yubormaydi: faqat joriy sahifa
(odatda 10 qator) yuboriladi, filtr va sahifalash SQL'da bajariladi.

URL parametrlari:
  page=N      — sahifa raqami (1 dan)
  per=N       — sahifadagi qatorlar soni
  f0, f1 ...  — ustun filtrlari (jadvaldagi ustun tartibi bo'yicha)
  q           — umumiy qidiruv (ba'zi jadvallarda)
"""
import math
from dataclasses import dataclass, field

from sqlalchemy import String, cast, false, func, or_
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.sql.expression import FunctionElement


class format_datetime(FunctionElement):
    """Sana/vaqtni matnga aylantirish — har bir baza o'z funksiyasi bilan:
    SQLite: strftime, PostgreSQL: to_char, MySQL/MariaDB: DATE_FORMAT.
    format_datetime(ustun, "%d.%m.%Y %H:%M:%S")  (faqat %d %m %Y %H %M %S)
    """
    type = String()
    name = "format_datetime"
    inherit_cache = True


_PG = {"%d": "DD", "%m": "MM", "%Y": "YYYY", "%H": "HH24", "%M": "MI", "%S": "SS"}
_MY = {"%d": "%d", "%m": "%m", "%Y": "%Y", "%H": "%H", "%M": "%i", "%S": "%s"}


def _fmt_args(element, compiler, **kw):
    col, fmt = list(element.clauses)
    return compiler.process(col, **kw), fmt.value


def _convert(fmt: str, table: dict) -> str:
    out = fmt
    for k, v in table.items():
        out = out.replace(k, "\x00" + v + "\x00")  # bir marta almashtirish (masalan, %M -> MI)
    return out.replace("\x00", "")


@compiles(format_datetime)
def _fd_sqlite(element, compiler, **kw):
    col, fmt = _fmt_args(element, compiler, **kw)
    return f"strftime('{fmt}', {col})"


@compiles(format_datetime, "postgresql")
def _fd_pg(element, compiler, **kw):
    col, fmt = _fmt_args(element, compiler, **kw)
    return f"to_char({col}, '{_convert(fmt, _PG)}')"


@compiles(format_datetime, "mysql")
@compiles(format_datetime, "mariadb")
def _fd_mysql(element, compiler, **kw):
    col, fmt = _fmt_args(element, compiler, **kw)
    # pymysql paramstyle=format: SQL ichidagi % belgilari ikkilanadi
    return "DATE_FORMAT({}, '{}')".format(col, _convert(fmt, _MY).replace("%", "%%"))


def like_pattern(value: str) -> str:
    """Foydalanuvchi matnini LIKE uchun xavfsiz qilish (% va _ belgilarini ekranlash)."""
    v = value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{v}%"


def text_filter(*cols):
    """Ustun(lar)da matn qidiruvi (katta-kichik harf farqsiz)."""
    def build(v):
        p = like_pattern(v)
        return or_(*[c.ilike(p, escape="\\") for c in cols])
    return build


def datetime_filter(col, fmt="%d.%m.%Y %H:%M:%S"):
    """Sana/vaqt ustuni: jadvalda ko'rinadigan formatda qidirish (masalan, "26.11.2026")."""
    def build(v):
        from sqlalchemy import literal
        return format_datetime(col, literal(fmt, literal_execute=True)).like(like_pattern(v), escape="\\")
    return build


def status_filter(col, labels: dict, translate):
    """Status ustuni: ko'rinadigan nom (joriy tilda yoki o'zbekcha) bo'yicha qidirish."""
    def build(v):
        v = v.lower()
        codes = [code for code, label in labels.items()
                 if v in translate(label).lower() or v in label.lower() or v in code]
        return col.in_(codes) if codes else false()
    return build


def any_column_filter(table):
    """Umumiy qidiruv: jadvalning istalgan ustunida (DB boshqaruvi uchun)."""
    def build(v):
        p = like_pattern(v)
        return or_(*[cast(c, String).ilike(p, escape="\\") for c in table.columns])
    return build


@dataclass
class Page:
    items: list
    total: int
    page: int
    per: int
    pages: int
    filters: dict = field(default_factory=dict)

    @property
    def start(self) -> int:
        return (self.page - 1) * self.per


def _int(value, default):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def paginate(request, query, filters, per_default=10, per_max=200, q_filter=None):
    """Filtrlarni qo'llab, joriy sahifani qaytaradi.

    filters   — ustun indeksi bo'yicha filtr quruvchilar ro'yxati (None = filtrsiz ustun)
    q_filter  — umumiy qidiruv quruvchisi (?q=)
    """
    params = request.query_params
    applied = {}
    for i, build in enumerate(filters):
        v = (params.get(f"f{i}") or "").strip()
        if v and build is not None:
            query = query.filter(build(v))
            applied[i] = v
    q = (params.get("q") or "").strip()
    if q and q_filter is not None:
        query = query.filter(q_filter(q))
        applied["q"] = q

    total = query.order_by(None).count()
    per = min(max(_int(params.get("per"), per_default), 1), per_max)
    pages = max(1, math.ceil(total / per))
    page = min(max(_int(params.get("page"), 1), 1), pages)
    items = query.offset((page - 1) * per).limit(per).all()
    return Page(items=items, total=total, page=page, per=per, pages=pages, filters=applied)
