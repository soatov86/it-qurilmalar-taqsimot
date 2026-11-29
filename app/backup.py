"""Zaxira nusxa: olish, ro'yxat, yuklab olish, tiklash va avtomatik kunlik zaxira.

Format — bazaga bog'liq emas (SQLite, PostgreSQL, MySQL o'rtasida ham tiklanadi): gzip ichida JSON qatorlar.
  1-qator:   {"format": "it-qurilmalar-zaxira", "version": 1, "created": ..., "db": "sqlite", "files": {...}}
  jadval:    {"table": "xodimlar", "columns": [...]}      — so'ng har bir qator: [qiymat, qiymat, ...]
  oxiri:     {"end": {"xodimlar": 120, ...}}               — qatorlar soni (fayl to'liqligini tekshirish)
files — DATA_DIR dagi logotip (base64). Sessiya kaliti zaxiraga kirmaydi.

Fayllar DATA_DIR/backups papkasida: it_zaxira_YYYYMMDD_HHMMSS_<turi>.json.gz
  turi: manual (qo'lda), auto (avtomatik), pre-restore (tiklashdan oldingi holat).

Tiklashda audit jurnali o'chirilmaydi: zaxiradagi yozuvlar joriy jurnalga qo'shiladi (takrorlanmasdan).
"""
import base64
import gzip
import io
import json
import logging
import os
import re
import threading
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from sqlalchemy import Boolean, Date, DateTime, delete, func, insert, select, text, update

from . import models
from .database import DATA_DIR, DIALECT, Base, SessionLocal, engine

log_ = logging.getLogger("it_hisobot.backup")

# Zaxiralar papkasi: BACKUP_DIR (masalan, boshqa disk yoki tarmoq papkasi) yoki DATA_DIR/backups
BACKUP_DIR = os.path.abspath(os.environ.get("BACKUP_DIR") or os.path.join(DATA_DIR, "backups"))
FORMAT = "it-qurilmalar-zaxira"
VERSION = 1
KINDS = {"manual": "Qo'lda", "auto": "Avtomatik", "pre-restore": "Tiklashdan oldin"}
MAX_UPLOAD = 500 * 1024 * 1024
AUDIT_TABLE = models.AuditYozuv.__tablename__
_NAME_RX = re.compile(r"^it_zaxira_(\d{8})_(\d{6})_(manual|auto|pre-restore)\.json\.gz$")
_BATCH = 1000
_lock = threading.Lock()


class BackupError(Exception):
    """Foydalanuvchiga ko'rsatiladigan xato (key — i18n kaliti)."""

    def __init__(self, key: str, *args):
        super().__init__(key)
        self.key = key
        self.args_ = args


@dataclass
class Zaxira:
    name: str
    size: int
    created: datetime
    kind: str

    @property
    def kind_label(self) -> str:
        return KINDS.get(self.kind, self.kind)


# ---------- Ro'yxat ----------
def list_backups() -> list:
    out = []
    if not os.path.isdir(BACKUP_DIR):
        return out
    for name in os.listdir(BACKUP_DIR):
        m = _NAME_RX.match(name)
        if not m:
            continue
        try:
            created = datetime.strptime(m.group(1) + m.group(2), "%Y%m%d%H%M%S")
            size = os.path.getsize(os.path.join(BACKUP_DIR, name))
        except (ValueError, OSError):
            continue
        out.append(Zaxira(name=name, size=size, created=created, kind=m.group(3)))
    out.sort(key=lambda z: (z.created, z.name), reverse=True)
    return out


def path_of(name: str) -> str:
    """Fayl yo'li (faqat shu papkadagi, nomi qoidaga mos fayl — boshqa joyga yo'l yo'q)."""
    if not _NAME_RX.match(name or ""):
        raise BackupError("Zaxira fayli topilmadi")
    path = os.path.join(BACKUP_DIR, name)
    if not os.path.isfile(path):
        raise BackupError("Zaxira fayli topilmadi")
    return path


def delete_backup(name: str) -> None:
    os.remove(path_of(name))


# ---------- Zaxira olish ----------
def _enc(v):
    if isinstance(v, datetime):
        return v.isoformat(sep=" ")
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, (bytes, bytearray)):
        return base64.b64encode(bytes(v)).decode("ascii")
    return v


def _logo_files(conn) -> dict:
    row = conn.execute(select(models.Sozlama.qiymat).where(models.Sozlama.kalit == "logo")).first()
    name = row[0] if row else ""
    if not name or os.path.basename(name) != name:
        return {}
    path = os.path.join(DATA_DIR, name)
    try:
        with open(path, "rb") as f:
            return {name: base64.b64encode(f.read()).decode("ascii")}
    except OSError:
        return {}


def _sqlite_snapshot(target: str):
    """Ishlayotgan SQLite bazasining izchil nusxasi (sqlite3 backup API) va unga engine."""
    import sqlite3

    from sqlalchemy import create_engine

    raw = engine.raw_connection()
    try:
        dst = sqlite3.connect(target)
        try:
            raw.driver_connection.backup(dst)
        finally:
            dst.close()
    finally:
        raw.close()
    return create_engine("sqlite:///" + target.replace("\\", "/"))


def create_backup(kind: str = "manual", now: datetime | None = None) -> Zaxira:
    with _lock:
        return _create(kind, now)


def _create(kind: str, now: datetime | None = None) -> Zaxira:
    os.makedirs(BACKUP_DIR, exist_ok=True)
    now = (now or datetime.now()).replace(microsecond=0)
    while True:
        name = f"it_zaxira_{now:%Y%m%d_%H%M%S}_{kind}.json.gz"
        path = os.path.join(BACKUP_DIR, name)
        if not os.path.exists(path):
            break
        now += timedelta(seconds=1)
    tmp = path + ".tmp"
    tables = Base.metadata.sorted_tables
    counts = {}
    snap = None
    try:
        # Barcha jadvallar bir lahzadagi holatda o'qiladi: SQLite — avval fayl nusxasi (backup API),
        # server bazalari — REPEATABLE READ tranzaksiyasi
        if DIALECT == "sqlite":
            snap = path + ".snap"
            src_eng = _sqlite_snapshot(snap)
            opts = {}
        else:
            src_eng, opts = engine, {"isolation_level": "REPEATABLE READ"}
        with src_eng.connect().execution_options(**opts) as conn, conn.begin():
            header = {"format": FORMAT, "version": VERSION, "created": now.isoformat(sep=" ", timespec="seconds"),
                      "db": DIALECT, "kind": kind, "files": _logo_files(conn)}
            with gzip.open(tmp, "wt", encoding="utf-8", compresslevel=6) as f:
                f.write(json.dumps(header, ensure_ascii=False) + "\n")
                for t in tables:
                    f.write(json.dumps({"table": t.name, "columns": [c.name for c in t.columns]}) + "\n")
                    n = 0
                    result = conn.execution_options(stream_results=True).execute(
                        select(t).order_by(*t.primary_key.columns))
                    for row in result:
                        f.write(json.dumps([_enc(v) for v in row], ensure_ascii=False) + "\n")
                        n += 1
                    counts[t.name] = n
                f.write(json.dumps({"end": counts}) + "\n")
        if snap:
            src_eng.dispose()
        os.replace(tmp, path)
    finally:
        for p in (tmp, snap):
            if p and os.path.exists(p):
                os.remove(p)
    return Zaxira(name=name, size=os.path.getsize(path), created=now, kind=kind)


# ---------- O'qish ----------
def read_backup(fileobj) -> dict:
    """Zaxira faylini o'qib tekshiradi: {"header": ..., "tables": {nom: (ustunlar, qatorlar)}}."""
    tables = {}
    header = None
    end = None
    current = None
    try:
        with gzip.open(fileobj, "rt", encoding="utf-8") as f:
            for i, line in enumerate(f):
                if not line.strip():
                    continue
                item = json.loads(line)
                if i == 0:
                    if not isinstance(item, dict) or item.get("format") != FORMAT:
                        raise BackupError("Bu fayl IT Qurilmalar zaxira nusxasi emas")
                    if int(item.get("version", 0)) > VERSION:
                        raise BackupError("Zaxira tizimning yangiroq versiyasida olingan. Avval tizimni yangilang.")
                    header = item
                elif isinstance(item, list):
                    if current is None:
                        raise BackupError("Zaxira fayli buzilgan")
                    current[1].append(item)
                elif isinstance(item, dict) and "table" in item:
                    current = (list(item.get("columns") or []), [])
                    tables[str(item["table"])] = current
                elif isinstance(item, dict) and "end" in item:
                    end = item["end"]
    except BackupError:
        raise
    except (OSError, EOFError, ValueError, UnicodeDecodeError):
        raise BackupError("Bu fayl IT Qurilmalar zaxira nusxasi emas") from None
    if header is None:
        raise BackupError("Bu fayl IT Qurilmalar zaxira nusxasi emas")
    if not isinstance(end, dict):
        raise BackupError("Zaxira fayli to'liq emas (oxiri yo'q)")
    for name, (cols, rows) in tables.items():
        if end.get(name) != len(rows) or any(len(r) != len(cols) for r in rows):
            raise BackupError("Zaxira fayli buzilgan")
    if "users" not in tables or not tables["users"][1]:
        raise BackupError("Zaxirada foydalanuvchilar yo'q")
    return {"header": header, "tables": tables}


def summary(data: dict) -> dict:
    return {name: len(rows) for name, (cols, rows) in data["tables"].items()}


# ---------- Tiklash ----------
def _dec(v, col):
    if v is None:
        return None
    if isinstance(col.type, DateTime):
        return datetime.fromisoformat(v) if isinstance(v, str) else v
    if isinstance(col.type, Date):
        return date.fromisoformat(v[:10]) if isinstance(v, str) else v
    if isinstance(col.type, Boolean):
        return bool(v)
    return v


def clear_tables(conn, tables) -> None:
    """Jadvallarni bo'shatish (bolalardan ota-onaga). O'z jadvaliga ishora qiluvchi ustunlar
    (users.created_by ...) avval NULL qilinadi — MySQL ularni bir so'rovda o'chirishga ruxsat bermaydi."""
    for t in tables:
        self_fk = [c.name for c in t.columns if any(fk.column.table is t for fk in c.foreign_keys)]
        if self_fk:
            conn.execute(update(t).values({k: None for k in self_fk}))
    for t in reversed(tables):
        conn.execute(delete(t))


def _rows_for(t, cols_in, rows):
    known = [(i, t.c[c]) for i, c in enumerate(cols_in) if c in t.c]
    for r in rows:
        yield {col.name: _dec(r[i], col) for i, col in known}


def restore(data: dict) -> Zaxira:
    """Bazani zaxiradan tiklash. Avval joriy holatning zaxirasi olinadi (pre-restore) — u qaytariladi."""
    with _lock:
        pre = _create("pre-restore")
        _restore(data)
        return pre


def _restore(data: dict) -> None:
    src = data["tables"]
    all_tables = Base.metadata.sorted_tables
    tables = [t for t in all_tables if t.name != AUDIT_TABLE]
    with engine.begin() as conn:
        clear_tables(conn, tables)
        for t in tables:
            if t.name not in src:
                continue
            cols_in, rows = src[t.name]
            self_fk = [c.name for c in t.columns if any(fk.column.table is t for fk in c.foreign_keys)]
            pk = [c.name for c in t.primary_key.columns]
            later = []
            batch = []
            for row in _rows_for(t, cols_in, rows):
                refs = {k: row[k] for k in self_fk if row.get(k) is not None}
                if refs:
                    later.append(({k: row[k] for k in pk}, refs))
                    for k in refs:
                        row[k] = None
                batch.append(row)
                if len(batch) >= _BATCH:
                    conn.execute(insert(t), batch)
                    batch = []
            if batch:
                conn.execute(insert(t), batch)
            for key, refs in later:
                conn.execute(update(t).where(*[t.c[k] == v for k, v in key.items()]).values(**refs))

        # Audit jurnali: zaxiradagi, joriy jurnalda yo'q yozuvlar qo'shiladi (yangi ID bilan)
        if AUDIT_TABLE in src:
            A = models.AuditYozuv.__table__
            sig_cols = ("vaqt", "amal", "obyekt", "obyekt_id", "user_login", "nomi")
            have = {tuple(r) for r in conn.execute(select(*[A.c[c] for c in sig_cols]))}
            cols_in, rows = src[AUDIT_TABLE]
            batch = []
            for row in _rows_for(A, cols_in, rows):
                row.pop("id", None)
                sig = tuple(row.get(c) for c in sig_cols)
                if sig in have:
                    continue
                have.add(sig)
                batch.append(row)
                if len(batch) >= _BATCH:
                    conn.execute(insert(A), batch)
                    batch = []
            if batch:
                conn.execute(insert(A), batch)

        # PostgreSQL: avtomatik ID hisoblagichlarini eng katta ID ga moslash
        if DIALECT == "postgresql":
            for t in all_tables:
                idc = t.c.get("id")
                if idc is not None and idc.primary_key and idc.autoincrement in (True, "auto"):
                    conn.execute(text(
                        f"SELECT setval(pg_get_serial_sequence('{t.name}', 'id'), "
                        f"COALESCE((SELECT MAX(id) FROM {t.name}), 1), "
                        f"(SELECT MAX(id) FROM {t.name}) IS NOT NULL)"))

    # Logotip fayli
    for name, b64 in (data["header"].get("files") or {}).items():
        if not isinstance(name, str) or os.path.basename(name) != name or not name.startswith("logo"):
            continue
        try:
            with open(os.path.join(DATA_DIR, name), "wb") as f:
                f.write(base64.b64decode(b64))
        except (OSError, ValueError):
            log_.warning("Logotipni tiklab bo'lmadi: %s", name)


# ---------- Avtomatik zaxira ----------
_wake = threading.Event()
_stop = threading.Event()
_thread = None
_audit_cleaned = None
CHECK_SECONDS = 60


def wake() -> None:
    """Sozlamalar o'zgarganda darhol tekshirish."""
    _wake.set()


def _int(v, default, lo, hi):
    try:
        return min(max(int(v), lo), hi)
    except (TypeError, ValueError):
        return default


def auto_tick(now: datetime | None = None) -> Zaxira | None:
    """Bir marta tekshirish: bugun avtomatik zaxira olinmagan va belgilangan soat o'tgan bo'lsa — oladi;
    ortiqcha eski avtomatik zaxiralarni va eski audit yozuvlarini o'chiradi."""
    global _audit_cleaned
    from . import audit, crud

    now = now or datetime.now()
    db = SessionLocal()
    try:
        cfg = crud.get_sozlamalar(db)
    finally:
        db.close()
    made = None
    if cfg.get("zaxira_avto") == "1":
        hour = _int(cfg.get("zaxira_soat"), 2, 0, 23)
        today = now.strftime("%Y%m%d")
        autos = [z for z in list_backups() if z.kind == "auto"]
        if now.hour >= hour and not any(z.name.startswith(f"it_zaxira_{today}_") for z in autos):
            made = create_backup("auto", now)
            db = SessionLocal()
            try:
                audit.log_commit(db, "zaxira", "zaxira", nomi=made.name, ozgarishlar={"fayl": [None, made.name]})
            finally:
                db.close()
            autos = [z for z in list_backups() if z.kind == "auto"]
        keep = _int(cfg.get("zaxira_saqlash"), 14, 1, 1000)
        for z in autos[keep:]:
            try:
                os.remove(os.path.join(BACKUP_DIR, z.name))
            except OSError:
                pass
    days = _int(cfg.get("audit_saqlash_kun"), 0, 0, 100000)
    if days and _audit_cleaned != now.date():
        with engine.begin() as conn:
            conn.execute(delete(models.AuditYozuv.__table__).where(
                models.AuditYozuv.vaqt < now - timedelta(days=days)))
        _audit_cleaned = now.date()
    return made


def _loop():
    while not _stop.is_set():
        try:
            auto_tick()
        except Exception:  # noqa: BLE001
            log_.exception("Avtomatik zaxira xatosi")
        _wake.wait(CHECK_SECONDS)
        _wake.clear()


def start_scheduler() -> None:
    global _thread
    if os.environ.get("AUTO_BACKUP", "").strip().lower() in ("0", "false", "no", "off"):
        return
    if _thread is None or not _thread.is_alive():
        _stop.clear()
        _thread = threading.Thread(target=_loop, name="zaxira-avto", daemon=True)
        _thread.start()


def stop_scheduler() -> None:
    _stop.set()
    _wake.set()


def upload_to_data(raw: bytes) -> dict:
    if len(raw) > MAX_UPLOAD:
        raise BackupError("Fayl juda katta")
    return read_backup(io.BytesIO(raw))
