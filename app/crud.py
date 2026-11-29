from datetime import date, datetime, time

from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from . import models, schemas
from .auth import hash_password


# ---------- User ----------
def get_user_by_login(db: Session, login: str):
    return db.query(models.User).filter(models.User.login == login).first()


def get_user_by_id(db: Session, user_id: int):
    return db.query(models.User).filter(models.User.id == user_id).first()


def get_users(db: Session):
    return db.query(models.User).order_by(models.User.login).all()


def count_admins(db: Session) -> int:
    return db.query(models.User).filter(models.User.role == "admin").count()


LDAP_PASSWORD_HASH = "!ldap"  # LDAP foydalanuvchisi: mahalliy parol bilan kirib bo'lmaydi


def create_user(db: Session, data: schemas.UserCreate, user_id: int | None = None, auth_source: str = "local"):
    existing = db.query(models.User).filter(models.User.login == data.login).first()
    if existing:
        raise HTTPException(400, f"Login '{data.login}' allaqachon mavjud")
    user = models.User(
        login=data.login,
        password_hash=LDAP_PASSWORD_HASH if auth_source == "ldap" else hash_password(data.password),
        auth_source=auth_source,
        full_name=data.full_name,
        tabel_raqami=data.tabel_raqami,
        telefon=data.telefon,
        izoh=data.izoh,
        role=data.role,
        created_by=user_id,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def update_user(db: Session, user: models.User, data: schemas.UserUpdate, user_id: int | None = None):
    if data.login is not None and data.login != user.login:
        existing = (
            db.query(models.User)
            .filter(models.User.login == data.login, models.User.id != user.id)
            .first()
        )
        if existing:
            raise HTTPException(400, f"Login '{data.login}' allaqachon mavjud")
        user.login = data.login
    if data.full_name is not None:
        user.full_name = data.full_name
    # Ixtiyoriy maydonlar: forma har doim yuboradi, bo'sh qiymat (None) = tozalash
    for field in ("tabel_raqami", "telefon", "izoh"):
        if field in data.model_fields_set:
            setattr(user, field, getattr(data, field))
    if data.role is not None:
        user.role = data.role
    if user_id is not None:
        user.updated_by = user_id
    db.commit()
    db.refresh(user)
    return user


def delete_user(db: Session, user: models.User):
    # FK pragma ON bo'lgani uchun, user o'chirilishidan oldin unga ishorali
    # created_by/updated_by havolalarni nolga tushiramiz (permissions ORM
    # cascade="all, delete-orphan" bilan avtomatik o'chadi).
    for model in (models.Xodim, models.Qurilma, models.Taqsimot, models.User, models.Inventarizatsiya):
        db.query(model).filter(model.created_by == user.id).update(
            {"created_by": None}, synchronize_session=False
        )
        db.query(model).filter(model.updated_by == user.id).update(
            {"updated_by": None}, synchronize_session=False
        )
    I = models.InventarizatsiyaIshtirokchi
    db.query(I).filter(I.user_id == user.id).delete(synchronize_session=False)
    db.delete(user)
    db.commit()


def reset_password(db: Session, user: models.User, new_password: str, must_change: bool = False):
    """Yangi parol: muddat qaytadan boshlanadi, ochiq sessiyalar bekor bo'ladi."""
    user.password_hash = hash_password(new_password)
    user.parol_ozgargan = datetime.now().replace(microsecond=0)
    user.parol_almashtirish = bool(must_change)
    user.sessiya_versiya = (user.sessiya_versiya or 0) + 1
    db.commit()


# ---------- Permission (ruhsatlar) ----------
def get_permissions_map(db: Session, user_id: int) -> dict:
    """{page: {action: bool}} — barcha sahifalar bo'yicha."""
    m = {
        page: {action: False for action in models.PERM_ACTIONS}
        for page in models.PERM_PAGES
    }
    rows = db.query(models.Permission).filter(models.Permission.user_id == user_id).all()
    for p in rows:
        if p.page in m:
            m[p.page] = {
                "view": bool(p.can_view),
                "add": bool(p.can_add),
                "edit": bool(p.can_edit),
                "delete": bool(p.can_delete),
            }
    return m


def user_has_perm(db: Session, user: models.User, page: str, action: str) -> bool:
    """Admin har doim ruxsatli."""
    if user is None:
        return False
    if user.role == "admin":
        return True
    return get_permissions_map(db, user.id).get(page, {}).get(action, False)


def set_user_page_permissions(
    db: Session, user_id: int, page: str, view: bool, add: bool, edit: bool, delete: bool
):
    p = (
        db.query(models.Permission)
        .filter(models.Permission.user_id == user_id, models.Permission.page == page)
        .first()
    )
    if not p:
        p = models.Permission(user_id=user_id, page=page)
        db.add(p)
    p.can_view = view
    p.can_add = add
    p.can_edit = edit
    p.can_delete = delete
    db.commit()


# ---------- Xodim ----------
def get_xodimlar(db: Session, skip: int = 0, limit: int = 1000):
    return (
        db.query(models.Xodim)
        .order_by(models.Xodim.ism_familiyasi)
        .offset(skip)
        .limit(limit)
        .all()
    )


def get_xodim(db: Session, xodim_id: int):
    return db.query(models.Xodim).filter(models.Xodim.id == xodim_id).first()


def create_xodim(db: Session, data: schemas.XodimCreate, user_id: int | None = None):
    existing = (
        db.query(models.Xodim)
        .filter(models.Xodim.tabel_raqami == data.tabel_raqami)
        .first()
    )
    if existing:
        raise HTTPException(400, f"Tabel raqami '{data.tabel_raqami}' allaqachon mavjud")
    xodim = models.Xodim(**data.model_dump())
    xodim.created_by = user_id
    db.add(xodim)
    db.commit()
    db.refresh(xodim)
    return xodim


def update_xodim(db: Session, xodim: models.Xodim, data: schemas.XodimUpdate, user_id: int | None = None):
    update_data = data.model_dump(exclude_unset=True)
    if "tabel_raqami" in update_data and update_data["tabel_raqami"] != xodim.tabel_raqami:
        existing = (
            db.query(models.Xodim)
            .filter(
                models.Xodim.tabel_raqami == update_data["tabel_raqami"],
                models.Xodim.id != xodim.id,
            )
            .first()
        )
        if existing:
            raise HTTPException(400, f"Tabel raqami '{update_data['tabel_raqami']}' allaqachon mavjud")
    for key, value in update_data.items():
        setattr(xodim, key, value)
    xodim.updated_at = datetime.utcnow()
    if user_id is not None:
        xodim.updated_by = user_id
    db.commit()
    db.refresh(xodim)
    return xodim


def delete_xodim(db: Session, xodim: models.Xodim):
    # Faol taqsimoti bor xodimni o'chirish mumkin emas
    # Faol = qurilma berilgan va bu yozuv qurilmaning eng so'nggisi
    max_ids = _max_taqsimot_ids(db)
    faol = (
        db.query(models.Taqsimot)
        .join(models.Qurilma, models.Taqsimot.qurilma_id == models.Qurilma.id)
        .filter(
            models.Taqsimot.xodim_id == xodim.id,
            models.Qurilma.status == models.QURILMA_BERILGAN,
        )
        .all()
    )
    if any(max_ids.get(t.qurilma_id) == t.id for t in faol):
        raise HTTPException(400, "Bu xodimda hali qaytarilmagan qurilma bor. Avval qurilmalarni qaytarib oling.")
    # Tarixi (taqsimot yozuvlari) bor xodimni o'chirish mumkin emas
    if db.query(models.Taqsimot).filter(models.Taqsimot.xodim_id == xodim.id).count() > 0:
        raise HTTPException(400, "Bu xodimning taqsimot tarixi bor. Avval tarix yozuvlarini o'chiring.")
    db.delete(xodim)
    db.commit()



# ---------- Qurilma ----------
def get_qurilmalar(db: Session, skip: int = 0, limit: int = 1000):
    # Vaqt bo'yicha: eng so'nggi amal (updated_at, yo'q bo'lsa created_at) tepada
    vaqt = func.coalesce(models.Qurilma.updated_at, models.Qurilma.created_at)
    return (
        db.query(models.Qurilma)
        .order_by(vaqt.desc(), models.Qurilma.inventar_raqami)
        .offset(skip)
        .limit(limit)
        .all()
    )


def get_qurilma(db: Session, qurilma_id: int):
    return db.query(models.Qurilma).filter(models.Qurilma.id == qurilma_id).first()


def _max_taqsimot_id(db: Session, qurilma_id: int) -> int | None:
    """Qurilmaning eng so'nggi taqsimot yozuvining ID si."""
    return (
        db.query(func.max(models.Taqsimot.id))
        .filter(models.Taqsimot.qurilma_id == qurilma_id)
        .scalar()
    )


def _max_taqsimot_ids(db: Session) -> dict:
    """Har bir qurilma uchun eng so'nggi taqsimot ID si: {qurilma_id: max_id}."""
    return dict(
        db.query(models.Taqsimot.qurilma_id, func.max(models.Taqsimot.id))
        .group_by(models.Taqsimot.qurilma_id)
        .all()
    )


def get_faol_taqsimotlar(db: Session):
    """Hozirgi faol taqsimotlar: qurilma berilgan va bu yozuv eng so'nggisi."""
    max_ids = _max_taqsimot_ids(db)
    rows = (
        db.query(models.Taqsimot)
        .join(models.Xodim, models.Taqsimot.xodim_id == models.Xodim.id)
        .join(models.Qurilma, models.Taqsimot.qurilma_id == models.Qurilma.id)
        .filter(models.Qurilma.status == models.QURILMA_BERILGAN)
        .order_by(models.Taqsimot.vaqt.desc(), models.Taqsimot.id.desc())
        .all()
    )
    return [t for t in rows if max_ids.get(t.qurilma_id) == t.id]


def qurilma_bandmi(db: Session, qurilma_id: int) -> bool:
    qurilma = get_qurilma(db, qurilma_id)
    return qurilma is not None and qurilma.status == models.QURILMA_BERILGAN


def create_qurilma(db: Session, data: schemas.QurilmaCreate, user_id: int | None = None,
                   qiymatlar: dict | None = None):
    existing = (
        db.query(models.Qurilma)
        .filter(models.Qurilma.inventar_raqami == data.inventar_raqami)
        .first()
    )
    if existing:
        raise HTTPException(400, f"Inventar raqami '{data.inventar_raqami}' allaqachon mavjud")
    existing_sn = (
        db.query(models.Qurilma)
        .filter(models.Qurilma.seria_raqami == data.seria_raqami)
        .first()
    )
    if existing_sn:
        raise HTTPException(400, f"Seriya raqami '{data.seria_raqami}' allaqachon mavjud")
    qurilma = models.Qurilma(**data.model_dump())
    qurilma.created_by = user_id
    db.add(qurilma)
    if qiymatlar:
        db.flush()  # qurilma.id kerak
        set_qurilma_qiymatlar(db, qurilma.id, qiymatlar)
    db.commit()
    db.refresh(qurilma)
    return qurilma


def update_qurilma(db: Session, qurilma: models.Qurilma, data: schemas.QurilmaUpdate, user_id: int | None = None,
                   qiymatlar: dict | None = None):
    update_data = data.model_dump(exclude_unset=True)
    if (
        "inventar_raqami" in update_data
        and update_data["inventar_raqami"] != qurilma.inventar_raqami
    ):
        existing = (
            db.query(models.Qurilma)
            .filter(
                models.Qurilma.inventar_raqami == update_data["inventar_raqami"],
                models.Qurilma.id != qurilma.id,
            )
            .first()
        )
        if existing:
            raise HTTPException(400, f"Inventar raqami '{update_data['inventar_raqami']}' allaqachon mavjud")
    if (
        "seria_raqami" in update_data
        and update_data["seria_raqami"] != qurilma.seria_raqami
    ):
        existing_sn = (
            db.query(models.Qurilma)
            .filter(
                models.Qurilma.seria_raqami == update_data["seria_raqami"],
                models.Qurilma.id != qurilma.id,
            )
            .first()
        )
        if existing_sn:
            raise HTTPException(400, f"Seriya raqami '{update_data['seria_raqami']}' allaqachon mavjud")
    for key, value in update_data.items():
        setattr(qurilma, key, value)
    if qiymatlar is not None:
        set_qurilma_qiymatlar(db, qurilma.id, qiymatlar)
    qurilma.updated_at = datetime.utcnow()
    if user_id is not None:
        qurilma.updated_by = user_id
    db.commit()
    db.refresh(qurilma)
    return qurilma


def delete_qurilma(db: Session, qurilma: models.Qurilma):
    if qurilma_bandmi(db, qurilma.id):
        raise HTTPException(400, "Bu qurilma hali qaytarilmagan. Avval qaytarib oling.")
    # Tarixi (taqsimot yozuvlari) bor qurilmani o'chirish mumkin emas
    if db.query(models.Taqsimot).filter(models.Taqsimot.qurilma_id == qurilma.id).count() > 0:
        raise HTTPException(400, "Bu qurilmaning taqsimot tarixi bor. Avval tarix yozuvlarini o'chiring.")
    # Inventarizatsiya hisobotlarida qurilma nusxasi qoladi, faqat havola uziladi
    I = models.InventarizatsiyaQator
    db.query(I).filter(I.qurilma_id == qurilma.id).update({"qurilma_id": None}, synchronize_session=False)
    db.delete(qurilma)
    db.commit()


# ---------- Taqsimot ----------
def get_taqsimotlar(
    db: Session,
    faol: bool | None = None,
    xodim_id: int | None = None,
    qurilma_id: int | None = None,
    turi: str | None = None,
    bo_lim_kodi: str | None = None,
    sana_oshdan: date | None = None,
    sana_gacha: date | None = None,
):
    q = (
        db.query(models.Taqsimot)
        .join(models.Xodim, models.Taqsimot.xodim_id == models.Xodim.id)
        .join(models.Qurilma, models.Taqsimot.qurilma_id == models.Qurilma.id)
    )
    if xodim_id:
        q = q.filter(models.Taqsimot.xodim_id == xodim_id)
    if qurilma_id:
        q = q.filter(models.Taqsimot.qurilma_id == qurilma_id)
    if turi:
        q = q.filter(models.Qurilma.turi == turi)
    if bo_lim_kodi:
        q = q.filter(models.Xodim.bo_lim_kodi == bo_lim_kodi)
    if sana_oshdan:
        q = q.filter(models.Taqsimot.vaqt >= datetime.combine(sana_oshdan, time.min))
    if sana_gacha:
        q = q.filter(models.Taqsimot.vaqt <= datetime.combine(sana_gacha, time.max))
    rows = q.order_by(models.Taqsimot.vaqt.desc()).all()
    if faol is not None:
        # Faol = qurilma hali berilgan va bu yozuv qurilmaning eng so'nggisi
        max_ids = _max_taqsimot_ids(db)

        def _is_faol(t):
            return (
                t.qurilma.status == models.QURILMA_BERILGAN
                and max_ids.get(t.qurilma_id) == t.id
            )

        rows = [t for t in rows if _is_faol(t) == bool(faol)]
    return rows


def get_taqsimot(db: Session, taqsimot_id: int):
    return (
        db.query(models.Taqsimot)
        .options(joinedload(models.Taqsimot.xodim), joinedload(models.Taqsimot.qurilma))
        .filter(models.Taqsimot.id == taqsimot_id)
        .first()
    )


def create_taqsimot(db: Session, data: schemas.TaqsimotCreate, user_id: int | None = None):
    qurilma = get_qurilma(db, data.qurilma_id)
    if not qurilma:
        raise HTTPException(400, "Qurilma topilmadi")
    # Eslatma: hisobdan chiqarilgan qurilmani ham berish mumkin — bu adashib
    # chiqarilgan qurilmani tiklash usuli (status yana 'berilgan' bo'ladi).
    xodim = get_xodim(db, data.xodim_id)
    if not xodim:
        raise HTTPException(400, "Xodim topilmadi")
    # Eslatma: qurilma oldin berilgan bo'lsa ham qayta berish mumkin.
    # Oldingi taqsimot yozuvi tarixda saqlanib qoladi, yangi yozuv eng so'nggi (faol) hisoblanadi.
    taqsimot = models.Taqsimot(**data.model_dump())
    taqsimot.created_by = user_id
    db.add(taqsimot)
    qurilma.status = models.QURILMA_BERILGAN
    db.commit()
    db.refresh(taqsimot)
    return taqsimot


# ---------- Statistika ----------
def get_statistika(db: Session) -> schemas.Statistika:
    jami_qurilmalar = db.query(func.count(models.Qurilma.id)).scalar() or 0
    # Faol taqsimotlar = hali berilgan qurilmalar soni
    faol_son = (
        db.query(func.count(models.Qurilma.id))
        .filter(models.Qurilma.status == models.QURILMA_BERILGAN)
        .scalar()
        or 0
    )
    hisobdan_chiqarilgan = (
        db.query(func.count(models.Qurilma.id))
        .filter(models.Qurilma.status == models.QURILMA_HISOB_CHIQARILGAN)
        .scalar()
        or 0
    )
    jami_xodimlar = db.query(func.count(models.Xodim.id)).scalar() or 0

    turi_stat = (
        db.query(models.Qurilma.turi, func.count(models.Qurilma.id))
        .group_by(models.Qurilma.turi)
        .all()
    )
    # Har bir bo'limdagi faol taqsimotlar: berilgan qurilma + eng so'nggi yozuv
    max_ids = _max_taqsimot_ids(db)
    bo_lim_rows = (
        db.query(
            models.Xodim.bo_lim_nomi, models.Taqsimot.id, models.Taqsimot.qurilma_id
        )
        .join(models.Taqsimot, models.Taqsimot.xodim_id == models.Xodim.id)
        .join(models.Qurilma, models.Taqsimot.qurilma_id == models.Qurilma.id)
        .filter(models.Qurilma.status == models.QURILMA_BERILGAN)
        .all()
    )
    bo_lim_counts: dict = {}
    for bo_lim_nomi, tid, qid in bo_lim_rows:
        if max_ids.get(qid) == tid:
            bo_lim_counts[bo_lim_nomi] = bo_lim_counts.get(bo_lim_nomi, 0) + 1
    bo_lim_stat = list(bo_lim_counts.items())

    return schemas.Statistika(
        jami_qurilmalar=jami_qurilmalar,
        band_qurilmalar=faol_son,
        bos_qurilmalar=jami_qurilmalar - faol_son - hisobdan_chiqarilgan,
        hisobdan_chiqarilgan=hisobdan_chiqarilgan,
        jami_xodimlar=jami_xodimlar,
        faol_taqsimotlar=faol_son,
        qurilmalar_turi=[(t, s) for t, s in turi_stat],
        qurilmalar_bo_lim=[(b, s) for b, s in bo_lim_stat],
    )


def qaytarish(db: Session, taqsimot: models.Taqsimot, data: schemas.TaqsimotQaytarish, user_id: int | None = None):
    qurilma = get_qurilma(db, taqsimot.qurilma_id)
    # Faqat faol taqsimotni qaytarish mumkin: qurilma berilgan va bu yozuv eng so'nggisi
    if not (
        qurilma
        and qurilma.status == models.QURILMA_BERILGAN
        and taqsimot.id == _max_taqsimot_id(db, taqsimot.qurilma_id)
    ):
        raise HTTPException(400, "Bu taqsimot allaqachon qaytarilgan")
    taqsimot.vaqt = data.vaqt
    if data.izoh:
        taqsimot.izoh = data.izoh
    if user_id is not None:
        taqsimot.updated_by = user_id
    # Qurilma statusini yangilash (faqat hisobdan chiqarilganlar saqlanadi)
    if qurilma.status != models.QURILMA_HISOB_CHIQARILGAN:
        qurilma.status = models.QURILMA_QAYTARILGAN
    db.commit()
    db.refresh(taqsimot)
    return taqsimot


def hisobdan_chiqarish(db: Session, qurilma: models.Qurilma, user_id: int | None = None,
                       vaqt: datetime | None = None, izoh: str | None = None):
    """Qurilmani hisobdan chiqarish (har qanday holatdagi qurilma).

    vaqt/izoh — Exceldan importda fayldagi qiymatlar; berilmasa hozirgi vaqt va standart izoh.
    """
    if qurilma.status == models.QURILMA_HISOB_CHIQARILGAN:
        raise HTTPException(400, "Bu qurilma allaqachon hisobdan chiqarilgan")
    # Eslatma: qurilma berilgan bo'lsa ham hisobdan chiqarish mumkin (oldingi holat hisobga olinmaydi).
    qurilma.status = models.QURILMA_HISOB_CHIQARILGAN
    qurilma.updated_at = datetime.utcnow()
    if user_id is not None:
        qurilma.updated_by = user_id
    # Tarixda hisobdan chiqarish yozuvi qoldirish (xodimsiz) — qurilma tarixda ko'rinadi
    taqsimot = models.Taqsimot(
        xodim_id=None,
        qurilma_id=qurilma.id,
        # Boshqa taqsimot vaqtlari (forma orqali) mahalliy vaqtda — shu bilan bir xil bo'lsin
        vaqt=vaqt or datetime.now().replace(microsecond=0),
        izoh=izoh or "Hisobdan chiqarildi",
        created_by=user_id,
    )
    db.add(taqsimot)
    db.commit()
    db.refresh(qurilma)
    return qurilma


def hisobdan_tiklash(db: Session, qurilma: models.Qurilma, vaqt: datetime, izoh: str | None = None,
                     user_id: int | None = None):
    """Adashib hisobdan chiqarilgan qurilmani omborga qaytarish (status -> 'qaytarilgan').

    Oldingi "Hisobdan chiqarildi" yozuvi tarixda o'zgarishsiz qoladi — tiklash
    alohida (xodimsiz) yangi yozuv sifatida qo'shiladi.
    """
    if qurilma.status != models.QURILMA_HISOB_CHIQARILGAN:
        raise HTTPException(400, "Bu qurilma hisobdan chiqarilmagan")
    qurilma.status = models.QURILMA_QAYTARILGAN
    qurilma.updated_at = datetime.utcnow()
    if user_id is not None:
        qurilma.updated_by = user_id
    db.add(models.Taqsimot(
        xodim_id=None,
        qurilma_id=qurilma.id,
        vaqt=vaqt,
        izoh=izoh or "Hisobdan tiklandi (qaytarildi)",
        created_by=user_id,
    ))
    db.commit()
    db.refresh(qurilma)
    return qurilma


# ---------- Sozlamalar ----------
def get_sozlamalar(db: Session) -> dict:
    """Barcha sozlamalar (yo'qlari standart qiymat bilan)."""
    out = dict(models.SOZLAMA_DEFAULTS)
    for s in db.query(models.Sozlama).all():
        if s.kalit in out:
            out[s.kalit] = s.qiymat or ""
    return out


def set_sozlamalar(db: Session, values: dict) -> None:
    """Faqat ma'lum kalitlarni saqlaydi (matn chetidagi bo'shliqlar olib tashlanadi)."""
    for kalit, qiymat in values.items():
        if kalit not in models.SOZLAMA_DEFAULTS:
            continue
        qiymat = (qiymat or "").strip()[:500]
        row = db.get(models.Sozlama, kalit)
        if row is None:
            db.add(models.Sozlama(kalit=kalit, qiymat=qiymat))
        else:
            row.qiymat = qiymat
    db.commit()


# ---------- Qo'shimcha maydonlar (qurilma) ----------
def get_maydonlar(db: Session) -> list:
    return db.query(models.QurilmaMaydon).order_by(models.QurilmaMaydon.tartib, models.QurilmaMaydon.id).all()


def maydon_qiymat_normalize(maydon: models.QurilmaMaydon, raw) -> str | None:
    """Kiritilgan qiymatni maydon turiga moslab saqlash ko'rinishiga keltiradi.
    Bo'sh — None. Noto'g'ri bo'lsa ValueError (xabar — tarjima kaliti)."""
    from .excel_io import parse_date  # aylanma importdan qochish

    if raw is None:
        return None
    if isinstance(raw, (int, float)) and not isinstance(raw, bool) and maydon.turi == "son":
        s = str(raw)
    else:
        s = raw if isinstance(raw, (date, datetime)) else str(raw).strip()
    if s == "":
        return None
    if maydon.turi == "sana":
        try:
            return parse_date(s).isoformat()
        except (ValueError, TypeError):
            raise ValueError("\"{0}\" maydoni uchun sana noto'g'ri: '{1}' (masalan: 25.11.2026)")
    if maydon.turi == "son":
        try:
            n = float(str(s).replace(" ", "").replace(",", "."))
        except ValueError:
            raise ValueError("\"{0}\" maydoni uchun son noto'g'ri: '{1}'")
        return str(int(n)) if n.is_integer() else repr(n)
    return str(s)[:500]


def maydon_qiymat_korinish(turi: str, qiymat: str | None) -> str:
    """Saqlangan qiymatni ko'rsatish uchun: sana -> dd.mm.yyyy."""
    if not qiymat:
        return ""
    if turi == "sana":
        try:
            return date.fromisoformat(qiymat).strftime("%d.%m.%Y")
        except ValueError:
            return qiymat
    return qiymat


def qiymatlar_map(db: Session, qurilma_ids) -> dict:
    """{qurilma_id: {maydon_id: qiymat}} — sahifadagi qurilmalar uchun bitta so'rov."""
    ids = list(qurilma_ids)
    out: dict = {}
    if not ids:
        return out
    V = models.QurilmaQiymat
    for i in range(0, len(ids), 900):  # SQLite parametrlar chegarasi
        for qid, mid, val in db.query(V.qurilma_id, V.maydon_id, V.qiymat).filter(V.qurilma_id.in_(ids[i:i + 900])):
            out.setdefault(qid, {})[mid] = val
    return out


def set_qurilma_qiymatlar(db: Session, qurilma_id: int, values: dict) -> None:
    """values: {maydon_id: qiymat|None}. None — qiymatni o'chiradi. Commit qilmaydi."""
    V = models.QurilmaQiymat
    existing = {v.maydon_id: v for v in db.query(V).filter(V.qurilma_id == qurilma_id).all()}
    for mid, val in values.items():
        row = existing.get(mid)
        if val is None:
            if row is not None:
                db.delete(row)
        elif row is None:
            db.add(V(qurilma_id=qurilma_id, maydon_id=mid, qiymat=val))
        else:
            row.qiymat = val


def qurilma_turlari_stat(db: Session) -> list:
    """[(turi, qurilmalar soni)] — Sozlamalardagi "Qurilma turlari" ro'yxati uchun."""
    Q = models.Qurilma
    return db.query(Q.turi, func.count(Q.id)).group_by(Q.turi).order_by(Q.turi).all()


def qurilma_turini_ozgartirish(db: Session, eski: str, yangi: str) -> int:
    """Turi nomini barcha qurilmalarda almashtiradi (yangi nom mavjud bo'lsa — birlashadi)."""
    Q = models.Qurilma
    n = db.query(Q).filter(Q.turi == eski).update({Q.turi: yangi}, synchronize_session=False)
    db.commit()
    return n


def taqsimot_amali(db: Session, taqsimot: models.Taqsimot) -> str | None:
    """Tarix yozuvi qaysi dalolatnomaga mos: 'berish' (qurilma hozir shu xodimda),
    'qaytarish' (xodimdan qaytarilgan) yoki None (xodimsiz yozuv: hisobdan chiqarish/tiklash)."""
    if taqsimot.xodim_id is None:
        return None
    qurilma = taqsimot.qurilma
    if (qurilma is not None and qurilma.status == models.QURILMA_BERILGAN
            and taqsimot.id == _max_taqsimot_id(db, taqsimot.qurilma_id)):
        return "berish"
    return "qaytarish"


def xodimdagi_qurilmalar(db: Session, xodim_id: int) -> list:
    """Xodimda hozir turgan qurilmalar: (taqsimot) ro'yxati — qurilma berilgan va yozuv eng so'nggisi."""
    from sqlalchemy.orm import aliased

    T, Q = models.Taqsimot, models.Qurilma
    T2 = aliased(models.Taqsimot)
    latest = (
        db.query(func.max(T2.id)).filter(T2.qurilma_id == T.qurilma_id).correlate(T).scalar_subquery()
    )
    return (
        db.query(T)
        .join(Q, T.qurilma_id == Q.id)
        .filter(T.xodim_id == xodim_id, Q.status == models.QURILMA_BERILGAN, T.id == latest)
        .order_by(T.vaqt, T.id)
        .all()
    )


def update_taqsimot(db: Session, taqsimot: models.Taqsimot, data: schemas.TaqsimotEdit, user_id: int | None = None):
    """Tarix yozuvini to'liq tahrirlash (qurilma / xodim / vaqt / izoh / status)."""
    if data.qurilma_id is not None and data.qurilma_id != taqsimot.qurilma_id:
        if not get_qurilma(db, data.qurilma_id):
            raise HTTPException(400, "Qurilma topilmadi")
        taqsimot.qurilma_id = data.qurilma_id
    if data.xodim_id is not None and data.xodim_id != taqsimot.xodim_id:
        if not get_xodim(db, data.xodim_id):
            raise HTTPException(400, "Xodim topilmadi")
        taqsimot.xodim_id = data.xodim_id
    if data.vaqt is not None:
        taqsimot.vaqt = data.vaqt
    # izoh har doim yangilanadi (bo'sh bo'lsa ham tozalash mumkin)
    taqsimot.izoh = data.izoh
    if user_id is not None:
        taqsimot.updated_by = user_id
    # Status belgilansa, qurilma statusini ham yangilaymiz (tahrirdan keyingi qurilma)
    if data.status is not None:
        if data.status not in models.QURILMA_STATUS_LABELS:
            raise HTTPException(400, "Noto'g'ri status")
        qurilma = get_qurilma(db, taqsimot.qurilma_id)
        if qurilma is not None and qurilma.status != data.status:
            qurilma.status = data.status
            qurilma.updated_at = datetime.utcnow()
            if user_id is not None:
                qurilma.updated_by = user_id
    db.commit()
    db.refresh(taqsimot)
    return taqsimot


def delete_taqsimot(db: Session, taqsimot: models.Taqsimot, user_id: int | None = None):
    """Tarix yozuvini o'chirish. Eng so'nggi (faol) yozuv o'chirilsa, qurilma
    'qaytarilgan' holatga qaytadi (faol taqsimot yo'qoladi)."""
    qurilma = get_qurilma(db, taqsimot.qurilma_id)
    is_last = taqsimot.id == _max_taqsimot_id(db, taqsimot.qurilma_id)
    db.delete(taqsimot)
    if is_last and qurilma is not None and qurilma.status == models.QURILMA_BERILGAN:
        qurilma.status = models.QURILMA_QAYTARILGAN
        qurilma.updated_at = datetime.utcnow()
        if user_id is not None:
            qurilma.updated_by = user_id
    db.commit()
