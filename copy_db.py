"""Ma'lumotlarni bir bazadan boshqasiga ko'chirish (masalan, SQLite -> PostgreSQL / MySQL).

  python copy_db.py --to postgresql://user:parol@server:5432/it_hisobot
  python copy_db.py --to mysql://user:parol@server:3306/it_hisobot
  python copy_db.py --from D:\\eski\\it_hisobot.db --to postgresql://...

--from berilmasa — joriy SQLite bazasi (DATA_DIR yoki loyiha papkasidagi it_hisobot.db).
Manba sifatida server bazasi ham bo'lishi mumkin: --from postgresql://...
Maqsad baza bo'sh bo'lishi kerak (jadvallar avtomatik yaratiladi); unda ma'lumot bo'lsa,
--force bilan avval tozalanadi. Manba bazasi o'zgartirilmaydi.

Ko'chirishdan oldin serverni to'xtating, so'ng .env da DATABASE_URL ni yangi bazaga yo'naltiring.
Eslatma: sessiya kaliti va logotip fayllari bazada emas — DATA_DIR papkasida qoladi.
"""
import argparse
import os
import sys

from sqlalchemy import create_engine, func, inspect, select, text, update

BATCH = 1000


def make_engine(spec: str):
    from app.database import normalize_database_url

    if "://" not in spec:  # fayl yo'li
        if not os.path.exists(spec):
            sys.exit(f"XATO: fayl topilmadi: {spec}")
        return create_engine("sqlite:///" + os.path.abspath(spec).replace("\\", "/"))
    return create_engine(normalize_database_url(spec))


def clear_tables(conn, metadata) -> None:
    """Barcha jadvallarni bo'shatish (bolalardan ota-onaga). O'z jadvaliga ishora qiluvchi ustunlar
    (users.created_by ...) avval NULL qilinadi — MySQL ularni bir so'rovda o'chirishga ruxsat bermaydi."""
    for t in metadata.sorted_tables:
        self_fk = [c.name for c in t.columns if any(fk.column.table is t for fk in c.foreign_keys)]
        if self_fk:
            conn.execute(update(t).values({k: None for k in self_fk}))
    for t in reversed(metadata.sorted_tables):
        conn.execute(t.delete())


def label(engine) -> str:
    u = engine.url
    if u.get_backend_name() == "sqlite":
        return f"SQLite {u.database}"
    return f"{u.get_backend_name()} {u.host}:{u.port or ''}/{u.database}"


def main() -> None:
    p = argparse.ArgumentParser(description="IT Qurilmalar: bazani ko'chirish (SQLite -> PostgreSQL / MySQL)")
    p.add_argument("--from", dest="src", help="manba: SQLite fayli yoki baza URL (standart: joriy it_hisobot.db)")
    p.add_argument("--to", dest="dst", required=True, help="maqsad baza URL, masalan postgresql://user:parol@host/db")
    p.add_argument("--force", action="store_true", help="maqsad bazadagi mavjud ma'lumotlarni o'chirib, qayta yozish")
    args = p.parse_args()

    # Manba standart qiymati — ilova ishlatadigan SQLite fayli (DATABASE_URL e'tiborga olinmaydi)
    os.environ.pop("DATABASE_URL", None)
    from app.database import Base, DB_FILE
    from app import models  # noqa: F401  (jadvallar ro'yxatga olinadi)

    src = make_engine(args.src or DB_FILE)
    dst = make_engine(args.dst)
    if src.url == dst.url:
        sys.exit("XATO: manba va maqsad bir xil")
    print(f"Manba:  {label(src)}")
    print(f"Maqsad: {label(dst)}")

    src_tables = set(inspect(src).get_table_names())
    if "users" not in src_tables:
        sys.exit("XATO: manbada ilova jadvallari topilmadi")

    Base.metadata.create_all(dst)
    tables = [t for t in Base.metadata.sorted_tables if t.name in src_tables]

    with dst.begin() as conn:
        busy = [t.name for t in tables if conn.execute(select(func.count()).select_from(t)).scalar()]
        if busy and not args.force:
            sys.exit("XATO: maqsad bazada ma'lumot bor (" + ", ".join(busy) + "). Qayta yozish uchun --force qo'shing.")
        clear_tables(conn, Base.metadata)

    total = {}
    with src.connect() as s, dst.begin() as d:
        for t in tables:
            have = {c["name"] for c in inspect(src).get_columns(t.name)}
            cols = [c for c in t.columns if c.name in have]
            # O'z jadvaliga ishora qiluvchi ustunlar (users.created_by ...) — avval NULL, keyin to'ldiriladi
            self_fk = [c.name for c in cols if any(fk.column.table is t for fk in c.foreign_keys)]
            pk = [c.name for c in t.primary_key.columns]
            later = []
            n = 0
            result = s.execute(select(*cols))
            while True:
                rows = result.fetchmany(BATCH)
                if not rows:
                    break
                batch = []
                for r in rows:
                    row = dict(r._mapping)
                    if self_fk:
                        refs = {k: row[k] for k in self_fk if row.get(k) is not None}
                        if refs:
                            later.append(({k: row[k] for k in pk}, refs))
                        for k in self_fk:
                            row[k] = None
                    batch.append(row)
                d.execute(t.insert(), batch)
                n += len(batch)
            for key, refs in later:
                d.execute(update(t).where(*[t.c[k] == v for k, v in key.items()]).values(**refs))
            total[t.name] = n
            print(f"  {t.name:<22} {n:>8} qator")

        # PostgreSQL: avtomatik ID hisoblagichlarini (sequence) eng katta ID ga moslash
        if dst.url.get_backend_name() == "postgresql":
            for t in tables:
                idc = t.c.get("id")
                if idc is not None and idc.primary_key and idc.autoincrement in (True, "auto"):
                    d.execute(text(
                        f"SELECT setval(pg_get_serial_sequence('{t.name}', 'id'), "
                        f"COALESCE((SELECT MAX(id) FROM {t.name}), 1), "
                        f"(SELECT MAX(id) FROM {t.name}) IS NOT NULL)"))

    # Tekshiruv: qatorlar soni teng bo'lishi kerak
    bad = []
    with src.connect() as s, dst.connect() as d:
        for t in tables:
            a = s.execute(select(func.count()).select_from(t)).scalar()
            b = d.execute(select(func.count()).select_from(t)).scalar()
            if a != b:
                bad.append(f"{t.name}: {a} != {b}")
    if bad:
        sys.exit("XATO: qatorlar soni mos emas: " + "; ".join(bad))
    print(f"Tayyor: {sum(total.values())} qator ko'chirildi, soni mos keldi.")
    print("Endi .env faylida DATABASE_URL ni yangi bazaga yo'naltiring va serverni qayta ishga tushiring.")


if __name__ == "__main__":
    main()
