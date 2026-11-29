"""Testlar uchun bazaga to'g'ridan-to'g'ri ulanish (SQLite, PostgreSQL yoki MySQL).

Testlar ba'zi natijalarni bazadan o'qib tekshiradi. Server qaysi bazada ishlasa, testlar ham
o'sha bazaga ulanadi: DATABASE_URL berilgan bo'lsa — PostgreSQL/MySQL, aks holda
DATA_DIR (yoki loyiha papkasi) dagi it_hisobot.db.

  con = testdb.connect()
  con.execute("SELECT id FROM users WHERE login=?", ("admin",)).fetchone()

SQL'da SQLite uslubidagi "?" belgilari ishlatiladi — kerak bo'lsa drayver uslubiga o'giriladi.
"""
import os
import sqlite3


def _sqlite_path() -> str:
    base = os.environ.get("DATA_DIR") or os.path.dirname(os.path.abspath(__file__))
    return os.environ.get("DB_PATH") or os.path.join(base, "it_hisobot.db")


class _Cursor:
    def __init__(self, cur):
        self._cur = cur

    def execute(self, sql, args=()):
        if args:
            sql = sql.replace("%", "%%").replace("?", "%s")
        self._cur.execute(sql, tuple(args) if args else None)
        return self

    def fetchone(self):
        return self._cur.fetchone()

    def fetchall(self):
        return self._cur.fetchall()

    def __iter__(self):
        return iter(self._cur.fetchall())


class _Conn:
    """sqlite3.Connection'ga o'xshash yupqa o'ram (execute / cursor / commit / close)."""

    def __init__(self, raw):
        self._raw = raw

    def cursor(self):
        return _Cursor(self._raw.cursor())

    def execute(self, sql, args=()):
        return self.cursor().execute(sql, args)

    def commit(self):
        self._raw.commit()

    def close(self):
        self._raw.close()


def index_names(table: str) -> list:
    """Jadval indekslari nomlari (har qanday bazada — SQLAlchemy inspector orqali)."""
    from sqlalchemy import create_engine, inspect

    url = os.environ.get("DATABASE_URL")
    if url:
        from app.database import normalize_database_url
        url = normalize_database_url(url)
    else:
        url = "sqlite:///" + _sqlite_path().replace("\\", "/")
    eng = create_engine(url)
    try:
        return [ix["name"] for ix in inspect(eng).get_indexes(table)]
    finally:
        eng.dispose()


def connect():
    url = os.environ.get("DATABASE_URL")
    if not url:
        return sqlite3.connect(_sqlite_path())
    from sqlalchemy.engine import make_url
    from app.database import normalize_database_url

    u = make_url(normalize_database_url(url))
    if u.get_backend_name() == "postgresql":
        import psycopg
        raw = psycopg.connect(host=u.host, port=u.port or 5432, user=u.username, password=u.password,
                              dbname=u.database, autocommit=True)
    else:
        import pymysql
        raw = pymysql.connect(host=u.host, port=u.port or 3306, user=u.username, password=u.password,
                              database=u.database, charset="utf8mb4", autocommit=True)
    return _Conn(raw)
