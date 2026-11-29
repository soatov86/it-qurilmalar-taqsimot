"""Inventarizatsiya: qurilmalarni joyida tekshirish.

Boshlanganda kutilgan qurilmalar ro'yxati (nusxa) olinadi. So'ng QR yorliq, inventar yoki seria raqami
skanerlanadi (telefon kamerasi, USB/Bluetooth skaner yoki qo'lda) — qurilma "topildi" deb belgilanadi.
Yakunlanganda topilmagan qurilmalar hisobotda qoladi.
"""
import json
import re
from datetime import datetime

from sqlalchemy import and_, case, func, insert, select
from sqlalchemy.orm import Session

from . import models

_QR_URL = re.compile(r"/q/(\d+)(?:[/?#]|$)")
QAMROV = {"hammasi": "Hisobdagi barcha qurilmalar", "berilgan": "Faqat xodimlardagi (berilgan)",
          "omborda": "Faqat omborda turgan (qaytarilgan)"}


def holders(db: Session) -> dict:
    """Berilgan qurilmalar: {qurilma_id: ("tabel Ism", bo'lim)} — eng so'nggi taqsimot yozuvi bo'yicha."""
    T, X, Q = models.Taqsimot, models.Xodim, models.Qurilma
    last = select(T.qurilma_id, func.max(T.id).label("tid")).group_by(T.qurilma_id).subquery()
    rows = db.execute(
        select(Q.id, X.tabel_raqami, X.ism_familiyasi, X.bo_lim_nomi)
        .join(last, last.c.qurilma_id == Q.id)
        .join(T, T.id == last.c.tid)
        .join(X, X.id == T.xodim_id)
        .where(Q.status == models.QURILMA_BERILGAN)
    ).all()
    return {qid: (f"{tabel} {ism}", bolim) for qid, tabel, ism, bolim in rows}


def bolimlar(db: Session) -> list:
    X = models.Xodim
    return [r[0] for r in db.query(X.bo_lim_nomi).distinct().order_by(X.bo_lim_nomi).all() if r[0]]


def turlar(db: Session) -> list:
    Q = models.Qurilma
    return [r[0] for r in db.query(Q.turi).distinct().order_by(Q.turi).all() if r[0]]


def ochiq(db: Session):
    I = models.Inventarizatsiya
    return db.query(I).filter(I.holat == models.INV_OCHIQ).order_by(I.id.desc()).first()


def _snapshot(q, holder, kutilgan=True, **extra) -> dict:
    return {"qurilma_id": q.id, "inventar_raqami": q.inventar_raqami, "turi": q.turi, "modeli": q.modeli,
            "seria_raqami": q.seria_raqami, "status": q.status,
            "xodim": holder[0] if holder else None, "bolim": holder[1] if holder else None,
            "kutilgan": kutilgan, **extra}


def create(db: Session, nomi: str, izoh: str | None, tanlangan_turlar: list, bolim: str | None, qamrov: str,
           user_id: int | None) -> models.Inventarizatsiya:
    """Yangi inventarizatsiya va kutilgan qurilmalar ro'yxati (chaqiruvchi commit qiladi)."""
    Q = models.Qurilma
    query = db.query(Q).filter(Q.status != models.QURILMA_HISOB_CHIQARILGAN)
    if tanlangan_turlar:
        query = query.filter(Q.turi.in_(tanlangan_turlar))
    if qamrov == "berilgan" or bolim:
        query = query.filter(Q.status == models.QURILMA_BERILGAN)
    elif qamrov == "omborda":
        query = query.filter(Q.status == models.QURILMA_QAYTARILGAN)
    hmap = holders(db)
    qurilmalar = [q for q in query.order_by(Q.inventar_raqami).all()
                  if not bolim or (hmap.get(q.id) and hmap[q.id][1] == bolim)]
    inv = models.Inventarizatsiya(
        nomi=nomi, izoh=izoh or None, holat=models.INV_OCHIQ, boshlangan=datetime.now().replace(microsecond=0),
        filtr=json.dumps({"turlar": tanlangan_turlar, "bolim": bolim or "", "qamrov": qamrov}, ensure_ascii=False),
        created_by=user_id)
    db.add(inv)
    db.flush()
    rows = [dict(_snapshot(q, hmap.get(q.id)), inv_id=inv.id) for q in qurilmalar]
    for i in range(0, len(rows), 1000):
        db.execute(insert(models.InventarizatsiyaQator), rows[i:i + 1000])
    return inv


def filtr_text(inv, translate) -> str:
    try:
        f = json.loads(inv.filtr or "{}")
    except ValueError:
        return ""
    parts = [translate(QAMROV.get(f.get("qamrov") or "hammasi", ""))]
    if f.get("turlar"):
        parts.append(translate("Turi:") + " " + ", ".join(f["turlar"]))
    if f.get("bolim"):
        parts.append(translate("Bo'lim:") + " " + f["bolim"])
    return "; ".join(p for p in parts if p)


def find_device(db: Session, kod: str):
    """Skanerlangan matn -> qurilma: QR havolasi (.../q/ID), inventar yoki seria raqami (katta-kichik harf farqsiz)."""
    kod = (kod or "").strip()
    if not kod:
        return None
    Q = models.Qurilma
    m = _QR_URL.search(kod)
    if m:
        return db.get(Q, int(m.group(1)))
    low = kod.lower()
    return (db.query(Q).filter(func.lower(Q.inventar_raqami) == low).first()
            or db.query(Q).filter(func.lower(Q.seria_raqami) == low).first())


def qator_of(db: Session, inv_id: int, qurilma_id: int):
    R = models.InventarizatsiyaQator
    return db.query(R).filter(R.inv_id == inv_id, R.qurilma_id == qurilma_id).first()


def mark(db: Session, inv, qurilma, login: str | None, joy: str | None):
    """Qurilmani topildi deb belgilash. -> (natija, qator): "topildi" | "oldin" (avval belgilangan) |
    "kutilmagan" (ro'yxatda yo'q edi — qo'shildi). Chaqiruvchi commit qiladi."""
    joy = (joy or "").strip()[:150] or None
    now = datetime.now().replace(microsecond=0)
    r = qator_of(db, inv.id, qurilma.id)
    if r is not None and r.topildi is not None:
        return "oldin", r
    if r is None:
        holder = holders(db).get(qurilma.id) if qurilma.status == models.QURILMA_BERILGAN else None
        r = models.InventarizatsiyaQator(**_snapshot(qurilma, holder, kutilgan=False), inv_id=inv.id)
        db.add(r)
    r.topildi, r.topgan, r.joy = now, (login or None), joy
    db.flush()
    return ("topildi" if r.kutilgan else "kutilmagan"), r


def natija_expr():
    R = models.InventarizatsiyaQator
    return case((R.kutilgan.is_(False), "kutilmagan"), (R.topildi.isnot(None), "topildi"), else_="topilmadi")


def natija(r) -> str:
    if not r.kutilgan:
        return "kutilmagan"
    return "topildi" if r.topildi else "topilmadi"


def stats(db: Session, inv_ids) -> dict:
    """{inv_id: {kutilgan, topildi, topilmadi, kutilmagan, foiz}}"""
    R = models.InventarizatsiyaQator
    ids = list(inv_ids)
    out = {i: {"kutilgan": 0, "topildi": 0, "topilmadi": 0, "kutilmagan": 0, "foiz": 0} for i in ids}
    if not ids:
        return out
    rows = db.query(
        R.inv_id,
        func.sum(case((R.kutilgan.is_(True), 1), else_=0)),
        func.sum(case((and_(R.kutilgan.is_(True), R.topildi.isnot(None)), 1), else_=0)),
        func.sum(case((R.kutilgan.is_(False), 1), else_=0)),
    ).filter(R.inv_id.in_(ids)).group_by(R.inv_id).all()
    for inv_id, kut, top, kutm in rows:
        kut, top, kutm = int(kut or 0), int(top or 0), int(kutm or 0)
        out[inv_id] = {"kutilgan": kut, "topildi": top, "topilmadi": kut - top, "kutilmagan": kutm,
                       "foiz": round(top * 100 / kut) if kut else 0}
    return out


# ---------- Ishtirokchilar ----------
def ishtirokchilar(db: Session, inv_id: int) -> list:
    """Tanlangan ishtirokchilar (User obyektlari, login bo'yicha)."""
    I, U = models.InventarizatsiyaIshtirokchi, models.User
    return db.query(U).join(I, I.user_id == U.id).filter(I.inv_id == inv_id).order_by(U.login).all()


def skanerlovchilar(db: Session) -> list:
    """Skanerlay oladigan faol foydalanuvchilar: adminlar va inventarizatsiyada "skanerlash" huquqi borlar."""
    U, P = models.User, models.Permission
    users = db.query(U).filter((U.is_active.is_(None)) | (U.is_active.is_(True))).order_by(U.login).all()
    perm = {p.user_id for p in db.query(P).filter(P.page == "inventarizatsiya", P.can_edit.is_(True)).all()}
    return [u for u in users if u.role == "admin" or u.id in perm]


def set_ishtirokchilar(db: Session, inv, user_ids) -> None:
    """Ishtirokchilarni almashtirish (faqat skanerlay oladiganlar). Chaqiruvchi commit qiladi."""
    I = models.InventarizatsiyaIshtirokchi
    allowed = {u.id for u in skanerlovchilar(db)}
    want = {int(x) for x in user_ids if str(x).isdigit() and int(x) in allowed}
    have = {r.user_id for r in db.query(I).filter(I.inv_id == inv.id).all()}
    if have - want:
        db.query(I).filter(I.inv_id == inv.id, I.user_id.in_(have - want)).delete(synchronize_session=False)
    for uid in want - have:
        db.add(I(inv_id=inv.id, user_id=uid))
    db.flush()


def ishtirokchi_text(users) -> str:
    return ", ".join(u.login for u in users)


def can_scan(db: Session, user, inv) -> bool:
    """Skanerlash: "skanerlash" huquqi va (ishtirokchilar tanlangan bo'lsa) ular orasida bo'lish. Admin — har doim."""
    if user is None or inv is None:
        return False
    if user.role == "admin":
        return True
    from . import crud
    if not crud.user_has_perm(db, user, "inventarizatsiya", "edit"):
        return False
    I = models.InventarizatsiyaIshtirokchi
    ids = [r[0] for r in db.query(I.user_id).filter(I.inv_id == inv.id).all()]
    return not ids or user.id in ids


def natija_labels(inv) -> dict:
    labels = dict(models.INV_NATIJA_LABELS)
    if inv.holat == models.INV_OCHIQ:
        labels["topilmadi"] = labels["kutilmoqda"]
    labels.pop("kutilmoqda")
    return labels
