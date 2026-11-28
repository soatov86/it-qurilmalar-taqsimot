import os

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, declarative_base

# SQLite fayli loyiha ildiz papkasida joylashadi (ishga tushirilgan papkaga bog'liq emas)
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SQLALCHEMY_DATABASE_URL = "sqlite:///" + os.path.join(_PROJECT_ROOT, "it_hisobot.db").replace("\\", "/")

engine = create_engine(
    SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}
)


@event.listens_for(engine, "connect")
def _enable_sqlite_foreign_keys(dbapi_connection, connection_record):
    """SQLite FK qoidalari default'da o'chiq emas — har bir ulanishda yoqamiz.
    Bu orfan yozuvlar (masalan, o'chirilgan xodim/qurilmaga ishorali taqsimot)
    yaratilishining oldini oladi."""
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
