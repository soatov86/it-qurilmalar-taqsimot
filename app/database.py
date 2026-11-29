import os

from sqlalchemy import create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker, declarative_base

# Ma'lumotlar papkasi: DATA_DIR (masalan, Docker'da /data) yoki loyiha ildizi.
# Unda baza (SQLite), sessiya kaliti (.it_hisobot_secret) va avtomatik sertifikatlar (certs/) saqlanadi.
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.abspath(os.environ.get("DATA_DIR") or _PROJECT_ROOT)
os.makedirs(DATA_DIR, exist_ok=True)

# SQLite fayli: DB_PATH (aniq yo'l) yoki DATA_DIR/it_hisobot.db
DB_FILE = os.path.abspath(os.environ.get("DB_PATH") or os.path.join(DATA_DIR, "it_hisobot.db"))


def normalize_database_url(url: str) -> str:
    """Qisqa yozuvlarni SQLAlchemy drayveri bilan to'ldiradi:
    postgresql://... -> postgresql+psycopg://...,  mysql://... / mariadb://... -> mysql+pymysql://...?charset=utf8mb4
    """
    url = url.strip()
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    for prefix in ("mysql://", "mariadb://"):
        if url.startswith(prefix):
            url = "mysql+pymysql://" + url[len(prefix):]
    if url.startswith(("mysql+pymysql://", "mariadb+pymysql://")) and "charset=" not in url:
        url += ("&" if "?" in url else "?") + "charset=utf8mb4"
    return url


# DATABASE_URL berilsa — PostgreSQL / MySQL / MariaDB, aks holda SQLite fayli
SQLALCHEMY_DATABASE_URL = normalize_database_url(os.environ.get("DATABASE_URL") or "") or \
    "sqlite:///" + DB_FILE.replace("\\", "/")
DIALECT = make_url(SQLALCHEMY_DATABASE_URL).get_backend_name()  # sqlite | postgresql | mysql
IS_SQLITE = DIALECT == "sqlite"

if IS_SQLITE:
    engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def _enable_sqlite_foreign_keys(dbapi_connection, connection_record):
        """SQLite FK qoidalari default'da o'chiq — har bir ulanishda yoqamiz.
        Bu orfan yozuvlar (masalan, o'chirilgan xodim/qurilmaga ishorali taqsimot)
        yaratilishining oldini oladi."""
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()
else:
    # Server bazalari: uzilgan ulanishlarni avtomatik tiklash, MySQL'ning 8 soatlik timeout'idan oldin yangilash
    engine = create_engine(SQLALCHEMY_DATABASE_URL, pool_pre_ping=True, pool_recycle=3600,
                           pool_size=10, max_overflow=20)


def database_label() -> str:
    """Baza haqida qisqa ma'lumot (parolsiz) — admin sahifasi va loglar uchun."""
    if IS_SQLITE:
        return f"SQLite: {DB_FILE}"
    u = make_url(SQLALCHEMY_DATABASE_URL)
    return f"{DIALECT}: {u.host or ''}{':' + str(u.port) if u.port else ''}/{u.database or ''}"


SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
