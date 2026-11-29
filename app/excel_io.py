"""Exceldan import (xodimlar, qurilmalar, foydalanuvchilar, qurilmalar tarixi).

Asosiy qoidalar:
  * Sarlavha qatori bo'yicha ustunlar topiladi — tartib ahamiyatsiz, nomlar UZ/RU/EN
    tillarining istalganida bo'lishi mumkin ("*" belgisi e'tiborga olinmaydi).
  * Avval BARCHA qatorlar tekshiriladi. Bitta xato bo'lsa ham hech narsa yozilmaydi
    (ImportFailed — qator raqamlari bilan xatolar ro'yxati).
  * Xatolar o'zbekcha kalit + argumentlar ko'rinishida qaytadi va endpointda
    foydalanuvchi tiliga tarjima qilinadi.
"""
import io
import re
import zipfile
from datetime import date, datetime, timedelta

from . import crud, models, security
from .auth import hash_password
from .i18n import _DICTS

MAX_BYTES = 10 * 1024 * 1024   # 10 MB
MAX_ROWS = 20000


class ImportFailed(Exception):
    """Import bekor qilindi. errors: [(qator_raqami | None, kalit, args), ...]"""

    def __init__(self, errors):
        super().__init__("import failed")
        self.errors = errors


# ---------- Sarlavhalar ----------
def _norm(s) -> str:
    s = str(s or "").strip().lower()
    s = s.replace("*", "")
    for ch in ("ʻ", "ʼ", "’", "‘", "`", "´"):
        s = s.replace(ch, "'")
    return re.sub(r"\s+", " ", s).strip()


def _aliases(labels) -> set:
    """O'zbekcha nom(lar) + ularning RU/EN tarjimalari (normallashtirilgan)."""
    out = set()
    for uz in labels:
        out.add(_norm(uz))
        for d in _DICTS.values():
            if uz in d:
                out.add(_norm(d[uz]))
    return out


def read_rows(data: bytes, fields: dict, required: list):
    """Excel faylni o'qib, [(qator_raqami, {maydon: qiymat}), ...] qaytaradi.

    fields   — {maydon: [o'zbekcha sarlavha nomlari]}
    required — majburiy ustunlar (maydon nomlari)
    """
    if not data:
        raise ImportFailed([(None, "Fayl tanlanmagan", ())])
    if len(data) > MAX_BYTES:
        raise ImportFailed([(None, "Fayl juda katta (ko'pi bilan {0} MB)", (MAX_BYTES // (1024 * 1024),))])
    try:
        from openpyxl import load_workbook
        wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    except (zipfile.BadZipFile, KeyError, ValueError, OSError):
        raise ImportFailed([(None, "Fayl .xlsx (Excel) formatida bo'lishi kerak", ())])
    ws = wb.active
    alias_map = {f: _aliases(labels) for f, labels in fields.items()}

    header = None
    col_map = {}
    rows = []
    for r_idx, row in enumerate(ws.iter_rows(values_only=True), start=1):
        if row is None or all(v is None or str(v).strip() == "" for v in row):
            continue
        if header is None:
            header = row
            for c_idx, v in enumerate(row):
                n = _norm(v)
                for f, al in alias_map.items():
                    if n in al and f not in col_map:
                        col_map[f] = c_idx
            missing = [f for f in required if f not in col_map]
            if missing:
                names = ", ".join(fields[f][0] for f in missing)
                wb.close()
                raise ImportFailed([(None, "Majburiy ustun(lar) topilmadi: {0}", (names,))])
            continue
        rec = {f: (row[c] if c < len(row) else None) for f, c in col_map.items()}
        rows.append((r_idx, rec))
        if len(rows) > MAX_ROWS:
            wb.close()
            raise ImportFailed([(None, "Juda ko'p qator (ko'pi bilan {0} ta)", (MAX_ROWS,))])
    wb.close()
    if header is None:
        raise ImportFailed([(None, "Fayl bo'sh", ())])
    if not rows:
        raise ImportFailed([(None, "Faylda ma'lumot qatorlari yo'q", ())])
    return rows


# ---------- Qiymatlarni o'qish ----------
def cell_str(v) -> str:
    """Katakdagi qiymat -> matn ("1234.0" emas, "1234")."""
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    if isinstance(v, datetime):
        return v.strftime("%d.%m.%Y %H:%M:%S")
    if isinstance(v, date):
        return v.strftime("%d.%m.%Y")
    return str(v).strip()


_DT_FORMATS = (
    "%d.%m.%Y %H:%M:%S", "%d.%m.%Y %H:%M", "%d.%m.%Y",
    "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%Y-%m-%d",
    "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%d/%m/%Y",
)


def parse_datetime(v):
    """Excel sanasi/matn -> datetime (o'qib bo'lmasa ValueError)."""
    if isinstance(v, datetime):
        return v.replace(microsecond=0)
    if isinstance(v, date):
        return datetime(v.year, v.month, v.day)
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        # Excel seriya raqami (1900 tizimi)
        return (datetime(1899, 12, 30) + timedelta(days=float(v))).replace(microsecond=0)
    s = str(v).strip()
    for fmt in _DT_FORMATS:
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            pass
    raise ValueError(s)


def parse_date(v):
    return parse_datetime(v).date()


def _check_len(errors, row_no, value, max_len, label):
    if value and len(value) > max_len:
        errors.append((row_no, "\"{0}\" juda uzun (ko'pi bilan {1} belgi)", (label, max_len)))


# =====================================================================
# 1) XODIMLAR — kalit: tabel raqami (mavjud bo'lsa yangilanadi)
# =====================================================================
XODIM_FIELDS = {
    "tabel": ["Tabel raqami"],
    "ism": ["Ism familiyasi"],
    "telefon": ["Telefon raqam", "Telefon"],
    "kod": ["Bo'lim kodi"],
    "nom": ["Bo'lim nomi"],
    "izoh": ["Izoh"],
}
XODIM_REQUIRED = ["tabel", "ism", "kod", "nom"]


def import_xodimlar(db, data: bytes, user_id: int, can_edit: bool):
    rows = read_rows(data, XODIM_FIELDS, XODIM_REQUIRED)
    existing = {x.tabel_raqami: x for x in db.query(models.Xodim).all()}
    errors, seen, plan = [], {}, []
    for row_no, r in rows:
        v = {k: cell_str(r.get(k)) for k in XODIM_FIELDS}
        for k in XODIM_REQUIRED:
            if not v[k]:
                errors.append((row_no, "\"{0}\" bo'sh", (XODIM_FIELDS[k][0],)))
        _check_len(errors, row_no, v["tabel"], 4, "Tabel raqami")
        _check_len(errors, row_no, v["ism"], 150, "Ism familiyasi")
        _check_len(errors, row_no, v["telefon"], 30, "Telefon raqam")
        _check_len(errors, row_no, v["kod"], 30, "Bo'lim kodi")
        _check_len(errors, row_no, v["nom"], 150, "Bo'lim nomi")
        _check_len(errors, row_no, v["izoh"], 1000, "Izoh")
        # "Izoh" ustuni faylda bo'lmasa, mavjud izoh o'zgarmaydi
        v["_has_izoh"] = "izoh" in r
        if v["tabel"]:
            if v["tabel"] in seen:
                errors.append((row_no, "Tabel raqami '{0}' faylda takrorlangan ({1}-qatorda ham bor)", (v["tabel"], seen[v["tabel"]])))
            seen.setdefault(v["tabel"], row_no)
            if v["tabel"] in existing and not can_edit:
                errors.append((row_no, "Tabel raqami '{0}' allaqachon mavjud (yangilash uchun tahrirlash huquqi kerak)", (v["tabel"],)))
        plan.append(v)
    if errors:
        raise ImportFailed(errors)

    added = updated = 0
    now = datetime.utcnow()
    for v in plan:
        x = existing.get(v["tabel"])
        if x is None:
            db.add(models.Xodim(tabel_raqami=v["tabel"], ism_familiyasi=v["ism"], telefon=v["telefon"] or None,
                                bo_lim_kodi=v["kod"], bo_lim_nomi=v["nom"], izoh=v["izoh"] or None,
                                created_by=user_id))
            added += 1
        else:
            x.ism_familiyasi, x.telefon = v["ism"], v["telefon"] or None
            x.bo_lim_kodi, x.bo_lim_nomi = v["kod"], v["nom"]
            if v["_has_izoh"]:
                x.izoh = v["izoh"] or None
            x.updated_at, x.updated_by = now, user_id
            updated += 1
    db.commit()
    return added, updated


# =====================================================================
# 2) QURILMALAR — kalit: inventar raqami (mavjud bo'lsa yangilanadi)
#    Status importda o'zgarmaydi (u faqat tarix orqali o'zgaradi).
# =====================================================================
QURILMA_FIELDS = {
    "inventar": ["Inventar raqami"],
    "turi": ["Turi", "Qurilma turi"],
    "modeli": ["Modeli"],
    "seria": ["Seria raqami", "Seriya raqami"],
    "sana": ["Berilgan sana"],
}
QURILMA_REQUIRED = ["inventar", "turi", "modeli", "seria"]


def import_qurilmalar(db, data: bytes, user_id: int, can_edit: bool):
    # Qo'shimcha maydonlar: ustun nomi — maydon nomi. Bo'sh katak — qiymat o'zgarmaydi.
    maydonlar = crud.get_maydonlar(db)
    fields = dict(QURILMA_FIELDS)
    for m in maydonlar:
        fields[f"m{m.id}"] = [m.nomi]
    rows = read_rows(data, fields, QURILMA_REQUIRED)
    all_q = db.query(models.Qurilma).all()
    by_inv = {q.inventar_raqami: q for q in all_q}
    seria_owner = {q.seria_raqami: q.inventar_raqami for q in all_q}
    errors, seen_inv, seen_sn, plan = [], {}, {}, []
    for row_no, r in rows:
        v = {k: cell_str(r.get(k)) for k in ("inventar", "turi", "modeli", "seria")}
        for k in QURILMA_REQUIRED:
            if not v[k]:
                errors.append((row_no, "\"{0}\" bo'sh", (QURILMA_FIELDS[k][0],)))
        _check_len(errors, row_no, v["inventar"], 50, "Inventar raqami")
        _check_len(errors, row_no, v["turi"], 50, "Turi")
        _check_len(errors, row_no, v["modeli"], 150, "Modeli")
        _check_len(errors, row_no, v["seria"], 100, "Seria raqami")
        sana = None
        raw = r.get("sana")
        if raw is not None and cell_str(raw):
            try:
                sana = parse_date(raw)
            except ValueError:
                errors.append((row_no, "Sana noto'g'ri: '{0}' (masalan: 25.11.2026)", (cell_str(raw),)))
        extra = {}
        for m in maydonlar:
            raw_m = r.get(f"m{m.id}")
            if raw_m is None or cell_str(raw_m) == "":
                continue
            try:
                extra[m.id] = crud.maydon_qiymat_normalize(m, raw_m)
            except ValueError as e:
                errors.append((row_no, str(e), (m.nomi, cell_str(raw_m))))
        if v["inventar"]:
            if v["inventar"] in seen_inv:
                errors.append((row_no, "Inventar raqami '{0}' faylda takrorlangan ({1}-qatorda ham bor)", (v["inventar"], seen_inv[v["inventar"]])))
            seen_inv.setdefault(v["inventar"], row_no)
            if v["inventar"] in by_inv and not can_edit:
                errors.append((row_no, "Inventar raqami '{0}' allaqachon mavjud (yangilash uchun tahrirlash huquqi kerak)", (v["inventar"],)))
        if v["seria"]:
            if v["seria"] in seen_sn:
                errors.append((row_no, "Seriya raqami '{0}' faylda takrorlangan ({1}-qatorda ham bor)", (v["seria"], seen_sn[v["seria"]])))
            seen_sn.setdefault(v["seria"], row_no)
            owner = seria_owner.get(v["seria"])
            if owner is not None and owner != v["inventar"]:
                errors.append((row_no, "Seriya raqami '{0}' boshqa qurilmada bor (inventar {1})", (v["seria"], owner)))
        plan.append((v, sana, extra))
    if errors:
        raise ImportFailed(errors)

    added = updated = 0
    now = datetime.utcnow()
    for v, sana, extra in plan:
        q = by_inv.get(v["inventar"])
        if q is None:
            db.add(models.Qurilma(inventar_raqami=v["inventar"], turi=v["turi"], modeli=v["modeli"],
                                  seria_raqami=v["seria"], berilgan_sana=sana or date.today(),
                                  created_by=user_id,
                                  qiymatlar=[models.QurilmaQiymat(maydon_id=mid, qiymat=val)
                                             for mid, val in extra.items() if val is not None]))
            added += 1
        else:
            q.turi, q.modeli, q.seria_raqami = v["turi"], v["modeli"], v["seria"]
            if extra:
                crud.set_qurilma_qiymatlar(db, q.id, extra)
            if sana:
                q.berilgan_sana = sana
            q.updated_at, q.updated_by = now, user_id
            updated += 1
    db.commit()
    return added, updated


# =====================================================================
# 3) FOYDALANUVCHILAR (admin) — kalit: login
# =====================================================================
USER_FIELDS = {
    "login": ["Login"],
    "ism": ["Ism familiyasi"],
    "tabel": ["Tabel raqami"],
    "telefon": ["Telefon", "Telefon raqam"],
    "rol": ["Rol"],
    "izoh": ["Izoh"],
    "parol": ["Parol"],
}
USER_REQUIRED = ["login"]
_ROLE_ALIASES = {
    "admin": _aliases(["Admin", "Admin (to'liq huquqlar)"]) | {"admin", "administrator", "администратор"},
    "user": _aliases(["User", "Foydalanuvchi", "User (cheklangan huquqlar)"]) | {"user", "foydalanuvchi"},
}


def import_users(db, data: bytes, admin_user):
    rows = read_rows(data, USER_FIELDS, USER_REQUIRED)
    existing = {u.login: u for u in db.query(models.User).all()}
    cfg = crud.get_sozlamalar(db)
    errors, seen, plan = [], {}, []
    for row_no, r in rows:
        v = {k: cell_str(r.get(k)) for k in USER_FIELDS}
        login = v["login"]
        if not login:
            errors.append((row_no, "\"{0}\" bo'sh", ("Login",)))
        elif not 3 <= len(login) <= 50:
            errors.append((row_no, "Login 3–50 belgidan iborat bo'lishi kerak: '{0}'", (login,)))
        _check_len(errors, row_no, v["ism"], 150, "Ism familiyasi")
        _check_len(errors, row_no, v["tabel"], 20, "Tabel raqami")
        _check_len(errors, row_no, v["telefon"], 30, "Telefon")
        _check_len(errors, row_no, v["izoh"], 1000, "Izoh")
        role = None
        if v["rol"]:
            n = _norm(v["rol"])
            role = next((code for code, al in _ROLE_ALIASES.items() if n in al), None)
            if role is None:
                errors.append((row_no, "Rol noto'g'ri: '{0}' (admin yoki user)", (v["rol"],)))
        user = existing.get(login)
        if v["parol"]:
            for key, args in security.check_password(v["parol"], cfg, login)[:1]:
                errors.append((row_no, key, args))
        if user is None and login and not v["parol"]:
            errors.append((row_no, "Yangi foydalanuvchi '{0}' uchun parol kerak", (login,)))
        if user is not None and user.id == admin_user.id and role == "user":
            errors.append((row_no, "O'z rolingizni o'zgartira olmaysiz", ()))
        if login:
            if login in seen:
                errors.append((row_no, "Login '{0}' faylda takrorlangan ({1}-qatorda ham bor)", (login, seen[login])))
            seen.setdefault(login, row_no)
        plan.append((v, role))
    if errors:
        raise ImportFailed(errors)

    added = updated = 0
    for v, role in plan:
        u = existing.get(v["login"])
        if u is None:
            db.add(models.User(login=v["login"], password_hash=hash_password(v["parol"]),
                               full_name=v["ism"], tabel_raqami=v["tabel"] or None,
                               telefon=v["telefon"] or None, izoh=v["izoh"] or None,
                               role=role or "user", created_by=admin_user.id))
            added += 1
        else:
            if v["ism"]:
                u.full_name = v["ism"]
            u.tabel_raqami = v["tabel"] or u.tabel_raqami
            u.telefon = v["telefon"] or u.telefon
            u.izoh = v["izoh"] or u.izoh
            if role:
                u.role = role
            if v["parol"] and u.auth_source != "ldap":
                u.password_hash = hash_password(v["parol"])
                u.parol_ozgargan = datetime.now().replace(microsecond=0)
                u.sessiya_versiya = (u.sessiya_versiya or 0) + 1
            u.updated_by = admin_user.id
            updated += 1
    db.commit()
    return added, updated


# =====================================================================
# 4) QURILMALAR TARIXI — berish / qaytarish / hisobdan chiqarish
#    Qatorlar vaqt bo'yicha tartibda bajariladi; har bir amal ilovadagi
#    tugmalar bilan bir xil qoidalarga bo'ysunadi.
# =====================================================================
TARIX_FIELDS = {
    "inventar": ["Inventar raqami"],
    "amal": ["Amal"],
    "tabel": ["Tabel raqami"],
    "vaqt": ["Vaqt"],
    "izoh": ["Izoh"],
}
TARIX_REQUIRED = ["inventar", "amal", "vaqt"]
_AMAL_ALIASES = {
    "berish": _aliases(["Berish (xodimga biriktirish)", "Berilgan"]) | {"berish", "issue", "выдача", "выдать"},
    "qaytarish": _aliases(["Qaytarish", "Qaytarilgan"]) | {"qaytarish", "return", "возврат"},
    "hisob": _aliases(["Hisobdan chiqarish", "Hisobdan chiqarilgan"]) | {"hisobdan chiqarish", "write off", "write-off", "списание"},
}


def import_tarix(db, data: bytes, user_id: int):
    rows = read_rows(data, TARIX_FIELDS, TARIX_REQUIRED)
    T = models.Taqsimot
    qur = {q.inventar_raqami: q for q in db.query(models.Qurilma).all()}
    xod = {x.tabel_raqami: x for x in db.query(models.Xodim).all()}
    errors, items = [], []
    for row_no, r in rows:
        inv, tabel, izoh = cell_str(r.get("inventar")), cell_str(r.get("tabel")), cell_str(r.get("izoh"))
        amal = next((code for code, al in _AMAL_ALIASES.items() if _norm(cell_str(r.get("amal"))) in al), None)
        if not inv:
            errors.append((row_no, "\"{0}\" bo'sh", ("Inventar raqami",)))
        elif inv not in qur:
            errors.append((row_no, "Qurilma topilmadi: inventar '{0}'", (inv,)))
        if amal is None:
            errors.append((row_no, "Amal noto'g'ri: '{0}' (Berish, Qaytarish yoki Hisobdan chiqarish)", (cell_str(r.get("amal")),)))
        if amal == "berish":
            if not tabel:
                errors.append((row_no, "Berish uchun \"Tabel raqami\" kerak", ()))
            elif tabel not in xod:
                errors.append((row_no, "Xodim topilmadi: tabel '{0}'", (tabel,)))
        _check_len(errors, row_no, izoh, 1000, "Izoh")
        vaqt = None
        raw = r.get("vaqt")
        if raw is None or not cell_str(raw):
            errors.append((row_no, "\"{0}\" bo'sh", ("Vaqt",)))
        else:
            try:
                vaqt = parse_datetime(raw)
            except ValueError:
                errors.append((row_no, "Vaqt noto'g'ri: '{0}' (masalan: 25.11.2026 14:30)", (cell_str(raw),)))
        items.append((row_no, inv, amal, tabel, vaqt, izoh))
    if errors:
        raise ImportFailed(errors)

    # Holatni simulyatsiya qilib tekshirish (bazaga yozmasdan): qurilma statusi va oxirgi vaqt
    items.sort(key=lambda it: (it[4], it[0]))
    state = {}
    for row_no, inv, amal, tabel, vaqt, izoh in items:
        q = qur[inv]
        if inv not in state:
            last = db.query(T.vaqt).filter(T.qurilma_id == q.id).order_by(T.vaqt.desc()).first()
            state[inv] = {"status": q.status, "last": last[0] if last else None}
        st = state[inv]
        if st["last"] and vaqt < st["last"]:
            errors.append((row_no, "Vaqt qurilmaning oxirgi yozuvidan ({0}) oldin bo'lishi mumkin emas",
                           (st["last"].strftime("%d.%m.%Y %H:%M:%S"),)))
            continue
        if amal == "berish":
            st["status"] = models.QURILMA_BERILGAN
        elif amal == "qaytarish":
            if st["status"] == models.QURILMA_QAYTARILGAN:
                errors.append((row_no, "Qurilma '{0}' berilmagan — qaytarib bo'lmaydi", (inv,)))
                continue
            st["status"] = models.QURILMA_QAYTARILGAN
        else:
            if st["status"] == models.QURILMA_HISOB_CHIQARILGAN:
                errors.append((row_no, "Qurilma '{0}' allaqachon hisobdan chiqarilgan", (inv,)))
                continue
            st["status"] = models.QURILMA_HISOB_CHIQARILGAN
        st["last"] = vaqt
    if errors:
        raise ImportFailed(sorted(errors, key=lambda e: e[0] or 0))

    # Bajarish — ilovadagi bilan bir xil crud funksiyalari orqali
    from . import schemas
    done = 0
    for row_no, inv, amal, tabel, vaqt, izoh in items:
        q = crud.get_qurilma(db, qur[inv].id)
        if amal == "berish":
            crud.create_taqsimot(db, schemas.TaqsimotCreate(
                xodim_id=xod[tabel].id, qurilma_id=q.id, vaqt=vaqt, izoh=izoh or None), user_id)
        elif amal == "qaytarish":
            if q.status == models.QURILMA_HISOB_CHIQARILGAN:
                crud.hisobdan_tiklash(db, q, vaqt, izoh or None, user_id)
            else:
                tid = crud._max_taqsimot_id(db, q.id)
                crud.qaytarish(db, crud.get_taqsimot(db, tid),
                               schemas.TaqsimotQaytarish(vaqt=vaqt, izoh=izoh or None), user_id)
        else:
            crud.hisobdan_chiqarish(db, q, user_id, vaqt=vaqt, izoh=izoh or None)
        done += 1
    return done
