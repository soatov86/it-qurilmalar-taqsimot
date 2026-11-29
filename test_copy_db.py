"""copy_db.py testi: SQLite -> DATABASE_URL (PostgreSQL / MySQL) ko'chirish.

Vaqtinchalik SQLite bazasi yaratiladi (turli turdagi qiymatlar bilan), DATABASE_URL dagi bazaga
--force bilan ko'chiriladi va qiymatlar solishtiriladi. DIQQAT: maqsad bazadagi ma'lumotlar o'chadi —
faqat sinov bazasida ishga tushiring. DATABASE_URL berilmasa — test o'tkazib yuboriladi.
"""
import os
import subprocess
import sys
import tempfile
from datetime import date, datetime

from sqlalchemy import create_engine, select

results = []


def check(name, ok, detail=""):
    results.append(ok)
    print(("PASS" if ok else "FAIL"), "-", name, detail)


URL = os.environ.get("DATABASE_URL")
if not URL:
    print("(DATABASE_URL berilmagan — test o'tkazib yuborildi)")
    sys.exit(0)

from app.database import Base, normalize_database_url  # noqa: E402
from app import models  # noqa: E402

tmp = tempfile.mkdtemp()
src_path = os.path.join(tmp, "manba.db")
src = create_engine("sqlite:///" + src_path.replace("\\", "/"))
Base.metadata.create_all(src)
with src.begin() as c:
    c.execute(models.User.__table__.insert(), [
        {"id": 1, "login": "admin", "password_hash": "x", "role": "admin", "is_active": True, "auth_source": "local",
         "created_by": None, "full_name": "Admin"},
        {"id": 2, "login": "ali", "password_hash": "y", "role": "user", "is_active": False, "auth_source": "ldap",
         "created_by": 3, "full_name": "Ali O'Reilly — «test»"},
        {"id": 3, "login": "vali", "password_hash": "z", "role": "user", "is_active": True, "auth_source": "local",
         "created_by": 1, "full_name": ""},
    ])
    c.execute(models.Xodim.__table__.insert(), [{"id": 7, "tabel_raqami": "0007", "ism_familiyasi": "Xodim 7",
                                                 "bo_lim_kodi": "K", "bo_lim_nomi": "Bo'lim"}])
    c.execute(models.Qurilma.__table__.insert(), [
        {"id": 10, "turi": "PC", "modeli": "M", "seria_raqami": "S10", "inventar_raqami": "I10",
         "berilgan_sana": date(2026, 3, 7), "status": "berilgan", "created_by": 2},
        {"id": 11, "turi": "PC", "modeli": "M", "seria_raqami": "S11", "inventar_raqami": "I11",
         "berilgan_sana": None, "status": "qaytarilgan", "created_by": None},
    ])
    c.execute(models.Taqsimot.__table__.insert(), [{"id": 50, "xodim_id": 7, "qurilma_id": 10,
                                                   "vaqt": datetime(2026, 4, 5, 13, 45, 10), "izoh": "test"}])
    c.execute(models.QurilmaMaydon.__table__.insert(), [{"id": 4, "nomi": "MAC", "turi": "matn", "tartib": 1}])
    c.execute(models.QurilmaQiymat.__table__.insert(), [{"qurilma_id": 10, "maydon_id": 4, "qiymat": "AA:BB"}])
    c.execute(models.Sozlama.__table__.insert(), [{"kalit": "org_nomi", "qiymat": "Test MChJ"}])
    c.execute(models.Permission.__table__.insert(), [{"user_id": 3, "page": "xodimlar", "can_view": True,
                                                     "can_add": False, "can_edit": True, "can_delete": False}])

env = dict(os.environ)
env.pop("DATABASE_URL", None)
root = os.path.dirname(os.path.abspath(__file__))
r = subprocess.run([sys.executable, os.path.join(root, "copy_db.py"), "--from", src_path, "--to", URL, "--force"],
                   capture_output=True, text=True, env=env, cwd=root)
print(r.stdout[-600:], r.stderr[-600:])
check("copy_db.py muvaffaqiyatli", r.returncode == 0 and "soni mos keldi" in r.stdout)

dst = create_engine(normalize_database_url(URL))
with dst.connect() as c:
    users = {u.login: u for u in c.execute(select(models.User.__table__))}
    check("Foydalanuvchilar va boolean qiymatlar", users["ali"].is_active in (False, 0) and users["admin"].is_active in (True, 1))
    check("O'z jadvaliga ishora (users.created_by)", users["ali"].created_by == 3 and users["vali"].created_by == 1)
    check("Unicode matn", users["ali"].full_name == "Ali O'Reilly — «test»", repr(users["ali"].full_name))
    q = c.execute(select(models.Qurilma.__table__).where(models.Qurilma.__table__.c.id == 10)).one()
    check("Sana (Date)", q.berilgan_sana == date(2026, 3, 7), repr(q.berilgan_sana))
    t = c.execute(select(models.Taqsimot.__table__)).one()
    check("Sana-vaqt (DateTime)", t.vaqt == datetime(2026, 4, 5, 13, 45, 10), repr(t.vaqt))
    check("Qo'shimcha maydon qiymati", c.execute(select(models.QurilmaQiymat.__table__.c.qiymat)).scalar() == "AA:BB")
    p = c.execute(select(models.Permission.__table__)).one()
    check("Huquqlar", bool(p.can_view) and not bool(p.can_add) and bool(p.can_edit))

# Ko'chirishdan keyin yangi yozuv: ID hisoblagichi (PostgreSQL sequence) to'g'ri bo'lishi kerak
with dst.begin() as c:
    res = c.execute(models.Qurilma.__table__.insert().values(turi="PC", modeli="Yangi", seria_raqami="S-new",
                                                            inventar_raqami="I-new", status="qaytarilgan"))
    new_id = res.inserted_primary_key[0]
check("Yangi yozuv ID si eskilaridan katta", new_id > 11, str(new_id))

r = subprocess.run([sys.executable, os.path.join(root, "copy_db.py"), "--from", src_path, "--to", URL],
                   capture_output=True, text=True, env=env, cwd=root)
check("--force'siz ma'lumotli bazaga yozmaydi", r.returncode != 0 and "--force" in (r.stdout + r.stderr))

# Tozalash: maqsad bazani bo'shatish
sys.path.insert(0, root)
from copy_db import clear_tables  # noqa: E402
with dst.begin() as c:
    clear_tables(c, Base.metadata)
dst.dispose()
src.dispose()

passed = sum(results)
print(f"\n{passed}/{len(results)} passed")
sys.exit(0 if passed == len(results) else 1)
