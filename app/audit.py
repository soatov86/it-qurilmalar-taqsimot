"""Audit jurnali: kim, qachon, nimani o'zgartirgani.

O'zgarishlar ORM darajasida avtomatik yoziladi (SQLAlchemy `after_flush` hodisasi): xodim, qurilma,
qo'shimcha maydon qiymatlari, taqsimot (berish / qaytarish / hisobdan chiqarish), foydalanuvchi va
uning huquqlari, sozlamalar. Har bir yozuvda maydon bo'yicha eski va yangi qiymat saqlanadi.

Amalni bajargan foydalanuvchi sessiyaga (`db.info`) biriktiriladi — `set_actor()` (main.current_user
chaqiradi). ORM'dan tashqaridagi amallar (kirish, import, zaxira, SQL konsol ...) `log()` bilan yoziladi.
Audit yozuvi asosiy o'zgarish bilan bitta tranzaksiyada saqlanadi: amal bekor bo'lsa, yozuv ham qolmaydi.
"""
import json
import logging
from datetime import date, datetime

from sqlalchemy import event, insert, inspect as sa_inspect, select

from . import models
from .database import SessionLocal

log_ = logging.getLogger("it_hisobot.audit")

AMAL_LABELS = {
    "qoshish": "Qo'shish",
    "ozgartirish": "O'zgartirish",
    "ochirish": "O'chirish",
    "berish": "Berish",
    "qaytarish": "Qaytarish",
    "hisobdan_chiqarish": "Hisobdan chiqarish",
    "tiklash": "Hisobdan tiklash",
    "tarix_qoshish": "Tarixga yozuv",
    "tarix_ozgartirish": "Tarixni tahrirlash",
    "tarix_ochirish": "Tarixdan o'chirish",
    "huquq": "Huquqlarni o'zgartirish",
    "kirish": "Tizimga kirish",
    "kirish_xato": "Muvaffaqiyatsiz kirish",
    "chiqish": "Tizimdan chiqish",
    "import": "Exceldan import",
    "zaxira": "Zaxira nusxa olish",
    "zaxira_tiklash": "Bazani zaxiradan tiklash",
    "zaxira_ochirish": "Zaxirani o'chirish",
    "zaxira_yuklash": "Zaxirani yuklab olish",
    "sql": "SQL so'rov",
    "inv_yakunlash": "Inventarizatsiyani yakunlash",
    "inv_ochish": "Inventarizatsiyani qayta ochish",
}

OBYEKT_LABELS = {
    "xodim": "Xodim",
    "qurilma": "Qurilma",
    "foydalanuvchi": "Foydalanuvchi",
    "maydon": "Qo'shimcha maydon",
    "qurilma_turi": "Qurilma turi",
    "sozlama": "Sozlamalar",
    "baza": "Ma'lumotlar bazasi",
    "zaxira": "Zaxira nusxa",
    "inventarizatsiya": "Inventarizatsiya",
}

# Ustun nomi -> ko'rinadigan nom (i18n lug'atidagi kalitlar)
FIELD_LABELS = {
    "tabel_raqami": "Tabel raqami",
    "ism_familiyasi": "Ism familiyasi",
    "telefon": "Telefon raqam",
    "bo_lim_kodi": "Bo'lim kodi",
    "bo_lim_nomi": "Bo'lim nomi",
    "izoh": "Izoh",
    "turi": "Turi",
    "modeli": "Modeli",
    "seria_raqami": "Seria raqami",
    "inventar_raqami": "Inventar raqami",
    "berilgan_sana": "Berilgan sana",
    "status": "Status",
    "login": "Login",
    "full_name": "Ism familiyasi",
    "role": "Rol",
    "auth_source": "Kirish manbasi",
    "is_active": "Faol",
    "parol": "Parol",
    "xodim": "Xodim",
    "vaqt": "Vaqt",
    "nomi": "Nomi",
    "tartib": "Tartib",
    "soni": "Soni",
    "fayl": "Fayl",
    "qatorlar": "Qatorlar",
    "natija": "Natija",
    "zaxira_oldin": "Tiklashdan oldingi zaxira",
    "org_nomi": "Tashkilot nomi",
    "org_bolim": "Bo'lim (IT xizmati)",
    "shahar": "Shahar / joy",
    "topshiruvchi_lavozim": "Lavozimi",
    "topshiruvchi_fio": "F.I.Sh.",
    "tizim_manzili": "Tizim manzili (QR kodlar uchun)",
    "logo": "Logotip",
    "zaxira_kodlar_yangi": "Yangi zaxira kodlar yaratildi",
    "kutilgan": "Kutilgan qurilmalar",
    "topildi": "Topildi",
    "topilmadi": "Topilmadi",
    "kutilmagan": "Ro'yxatda yo'q edi",
    "filtr": "Ro'yxat",
    "ishtirokchilar": "Kim skanerlaydi",
    # AD / LDAP sozlamalari
    "ldap_yoqilgan": "AD/LDAP orqali kirishni yoqish",
    "ldap_rejim": "Server turi",
    "ldap_server": "Server manzili",
    "ldap_domen": "Domen",
    "ldap_base_dn": "Qidiruv bazasi (Base DN)",
    "ldap_bind_dn": "Xizmat hisobi (Bind DN)",
    "ldap_bind_parol": "Xizmat hisobi paroli",
    "ldap_filtr": "Foydalanuvchi filtri (ixtiyoriy)",
    "ldap_guruh": "Ruxsat berilgan guruh (ixtiyoriy)",
    "ldap_starttls": "ldap:// ulanishda StartTLS ishlatish",
    "ldap_sert_tekshir": "Server sertifikatini tekshirish",
    "ldap_avto": "Birinchi kirganda foydalanuvchini avtomatik yaratish (huquqlarsiz — admin keyin beradi)",
    # Zaxira va audit sozlamalari
    "zaxira_avto": "Har kuni avtomatik zaxira olish",
    "zaxira_soat": "Soat",
    "zaxira_saqlash": "Nechta avtomatik zaxira saqlansin",
    "audit_saqlash_kun": "Audit jurnali saqlanadigan muddat (kun)",
    # Xavfsizlik
    "parol_almashtirish": "Keyingi kirishda parolni almashtirish",
    "ikki_bosqich_holat": "Ikki bosqichli kirish",
    "tasdiq": "Ikkinchi bosqich",
    "parol_min_uzunlik": "Parolning eng kam uzunligi",
    "parol_harf_raqam": "Harf va raqam bo'lishi shart",
    "parol_katta_kichik": "Katta va kichik harf bo'lishi shart",
    "parol_belgi": "Maxsus belgi bo'lishi shart",
    "parol_muddat_kun": "Parol amal qilish muddati (kun)",
    "parol_kuchsiz_almashtir": "Talabga mos bo'lmagan parolni kirishda almashtirish",
    "ikki_bosqich": "Ikki bosqichli kirish",
}

# "1" / "" ko'rinishidagi belgi (checkbox) sozlamalari — Ha / Yo'q
_FLAG_SETTINGS = {"ldap_yoqilgan", "ldap_starttls", "ldap_sert_tekshir", "ldap_avto", "zaxira_avto",
                  "parol_harf_raqam", "parol_katta_kichik", "parol_belgi", "parol_kuchsiz_almashtir"}
# Foydalanuvchining jurnalga yozilmaydigan (maxfiy yoki texnik) ustunlari
_USER_HIDDEN = {"password_hash", "totp_secret", "totp_oxirgi", "zaxira_kodlar", "sessiya_versiya", "parol_ozgargan"}

_IGNORE = {"id", "created_at", "updated_at", "created_by", "updated_by"}
_SECRET = "•••"
_SECRET_SETTINGS = {"ldap_bind_parol"}
_MAX_VALUE = 500


def _jv(v):
    """Qiymatni JSON uchun: sana/vaqt — matn, uzun matn qisqartiriladi."""
    if v is None or isinstance(v, (bool, int, float)):
        return v
    if isinstance(v, datetime):
        return v.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(v, date):
        return v.isoformat()
    s = str(v)
    return s if len(s) <= _MAX_VALUE else s[:_MAX_VALUE] + "…"


# ---------- Foydalanuvchi (amal bajaruvchi) ----------
def set_actor(db, user, ip: str | None = None) -> None:
    db.info["audit_actor"] = (user.id, user.login, ip) if user is not None else None


def actor_of(db):
    return db.info.get("audit_actor") or (None, None, None)


class suppressed:
    """`with audit.suppressed(db):` — ichidagi ORM o'zgarishlari alohida yozilmaydi (masalan, import:
    minglab qator o'rniga bitta umumiy yozuv)."""

    def __init__(self, db):
        self.db = db

    def __enter__(self):
        self.prev = self.db.info.get("audit_off")
        self.db.info["audit_off"] = True
        return self

    def __exit__(self, *exc):
        self.db.info["audit_off"] = self.prev
        return False


def _row(db, amal, obyekt, obyekt_id=None, nomi=None, ozgarishlar=None, actor=None):
    uid, login, ip = actor if actor is not None else actor_of(db)
    return {
        "vaqt": datetime.now().replace(microsecond=0),
        "user_id": uid,
        "user_login": (login or None) and str(login)[:50],
        "ip": (ip or None) and str(ip)[:45],
        "amal": amal,
        "obyekt": obyekt,
        "obyekt_id": obyekt_id,
        "nomi": (nomi or None) and str(nomi)[:300],
        "ozgarishlar": json.dumps(ozgarishlar, ensure_ascii=False) if ozgarishlar else None,
    }


def log(db, amal, obyekt, obyekt_id=None, nomi=None, ozgarishlar=None, actor=None) -> None:
    """Qo'lda yozuv (joriy tranzaksiyada; chaqiruvchi commit qiladi). `db` — Session yoki Connection."""
    db.execute(insert(models.AuditYozuv.__table__).values(**_row(db, amal, obyekt, obyekt_id, nomi, ozgarishlar, actor)))


def log_commit(db, *args, **kwargs) -> None:
    """Yozib, darhol saqlash (xato bo'lsa — asosiy ishni buzmaydi, faqat logga yoziladi)."""
    try:
        log(db, *args, **kwargs)
        db.commit()
    except Exception:  # noqa: BLE001
        db.rollback()
        log_.exception("Audit yozuvini saqlab bo'lmadi")


# ---------- ORM o'zgarishlarini yig'ish ----------
def _cols(state):
    return [a.key for a in state.mapper.column_attrs if a.key not in _IGNORE]


def _snapshot(state, keys=None) -> dict:
    """Obyekt qiymatlari {maydon: [None, qiymat]} (qo'shish) — bo'sh qiymatlarsiz."""
    out = {}
    for k in keys or _cols(state):
        v = state.dict.get(k)
        if v is not None and v != "":
            out[k] = v
    return out


def _diff(state, keys=None) -> dict:
    """O'zgargan maydonlar {maydon: (eski, yangi)}."""
    out = {}
    for k in keys or _cols(state):
        h = state.attrs[k].history
        if not h.has_changes():
            continue
        old = h.deleted[0] if h.deleted else None
        new = h.added[0] if h.added else None
        if old != new:
            out[k] = (old, new)
    return out


class _Collector:
    def __init__(self, session):
        self.s = session
        self.conn = session.connection()
        self.entries = {}   # kalit -> {amal, obyekt, obyekt_id, nomi, changes}
        self.order = []
        self.cache = {}
        self.new = list(session.new)
        self.deleted = list(session.deleted)
        self.dirty = [o for o in session.dirty if o not in session.deleted]
        self.deleted_ids = {(type(o), sa_inspect(o).dict.get("id")) for o in self.deleted}

    # --- yordamchilar ---
    def entry(self, key, amal, obyekt, obyekt_id, nomi):
        e = self.entries.get(key)
        if e is None:
            e = self.entries[key] = {"amal": amal, "obyekt": obyekt, "obyekt_id": obyekt_id,
                                     "nomi": nomi, "changes": {}}
            self.order.append(key)
        return e

    def is_deleted(self, model, oid) -> bool:
        return (model, oid) in self.deleted_ids

    def in_session(self, model, oid):
        for o in self.dirty + self.new:
            if isinstance(o, model) and sa_inspect(o).dict.get("id") == oid:
                return o
        return None

    def _lookup(self, key, stmt):
        if key not in self.cache:
            self.cache[key] = self.conn.execute(stmt).first()
        return self.cache[key]

    def qurilma_nomi(self, qid):
        Q = models.Qurilma
        r = self._lookup(("q", qid), select(Q.inventar_raqami, Q.turi, Q.modeli).where(Q.id == qid))
        return f"{r[0]} ({r[1]} {r[2]})" if r else f"#{qid}"

    def qurilma_status(self, qid):
        """(eski, yangi) status: shu flush'da o'zgargan bo'lsa — tarixdan, aks holda bazadan."""
        o = self.in_session(models.Qurilma, qid)
        if o is not None:
            d = _diff(sa_inspect(o), ["status"])
            if "status" in d:
                return d["status"]
            st = sa_inspect(o).dict.get("status")
            return st, st
        r = self._lookup(("qs", qid), select(models.Qurilma.status).where(models.Qurilma.id == qid))
        return (r[0], r[0]) if r else (None, None)

    def xodim_nomi(self, xid):
        if xid is None:
            return None
        X = models.Xodim
        r = self._lookup(("x", xid), select(X.tabel_raqami, X.ism_familiyasi).where(X.id == xid))
        return f"{r[0]} {r[1]}" if r else f"#{xid}"

    def user_login(self, uid):
        r = self._lookup(("u", uid), select(models.User.login).where(models.User.id == uid))
        return r[0] if r else f"#{uid}"

    def maydon_nomi(self, mid):
        r = self._lookup(("m", mid), select(models.QurilmaMaydon.nomi).where(models.QurilmaMaydon.id == mid))
        return r[0] if r else f"#{mid}"

    def objs(self, model):
        return ([("new", o) for o in self.new if isinstance(o, model)]
                + [("dirty", o) for o in self.dirty if isinstance(o, model)]
                + [("deleted", o) for o in self.deleted if isinstance(o, model)])

    # --- modellar ---
    def taqsimotlar(self):
        self.folded = set()  # status o'zgarishi taqsimot yozuviga qo'shilgan qurilmalar
        for kind, o in self.objs(models.Taqsimot):
            st = sa_inspect(o)
            d = st.dict
            tid, qid = d.get("id"), d.get("qurilma_id")
            if kind == "deleted":
                if self.is_deleted(models.Qurilma, qid) or self.is_deleted(models.Xodim, d.get("xodim_id")):
                    continue
                e = self.entry(("t", tid), "tarix_ochirish", "qurilma", qid, self.qurilma_nomi(qid))
                e["changes"].update({k: (v, None) for k, v in {
                    "xodim": self.xodim_nomi(d.get("xodim_id")), "vaqt": d.get("vaqt"), "izoh": d.get("izoh")}.items()
                    if v is not None})
                continue
            old_st, new_st = self.qurilma_status(qid)
            status_change = {"status": (old_st, new_st)} if old_st != new_st else {}
            if kind == "new":
                if d.get("xodim_id") is not None:
                    amal = "berish"
                elif new_st == models.QURILMA_HISOB_CHIQARILGAN and old_st != new_st:
                    amal = "hisobdan_chiqarish"
                elif old_st == models.QURILMA_HISOB_CHIQARILGAN and new_st == models.QURILMA_QAYTARILGAN:
                    amal = "tiklash"
                else:
                    amal = "tarix_qoshish"
                e = self.entry(("t", tid), amal, "qurilma", qid, self.qurilma_nomi(qid))
                ch = {"xodim": (None, self.xodim_nomi(d.get("xodim_id"))), "vaqt": (None, d.get("vaqt")),
                      "izoh": (None, d.get("izoh"))}
                e["changes"].update({k: v for k, v in ch.items() if v[1] is not None})
            else:
                diff = _diff(st)
                if not diff and not status_change:
                    continue
                amal = "qaytarish" if (old_st == models.QURILMA_BERILGAN and new_st == models.QURILMA_QAYTARILGAN) \
                    else "tarix_ozgartirish"
                e = self.entry(("t", tid), amal, "qurilma", qid, self.qurilma_nomi(qid))
                for k, (a, b) in diff.items():
                    if k == "xodim_id":
                        e["changes"]["xodim"] = (self.xodim_nomi(a), self.xodim_nomi(b))
                    elif k != "qurilma_id":
                        e["changes"][k] = (a, b)
            if status_change:
                e["changes"].update(status_change)
                self.folded.add(qid)

    def simple(self, model, obyekt, nomi_fn):
        for kind, o in self.objs(model):
            st = sa_inspect(o)
            oid = st.dict.get("id")
            nomi = nomi_fn(st.dict)
            if kind == "new":
                e = self.entry((obyekt, oid), "qoshish", obyekt, oid, nomi)
                e["changes"].update({k: (None, v) for k, v in _snapshot(st).items()})
            elif kind == "deleted":
                e = self.entry((obyekt, oid), "ochirish", obyekt, oid, nomi)
                e["changes"].update({k: (v, None) for k, v in _snapshot(st).items()})
            else:
                diff = _diff(st)
                if model is models.Qurilma and oid in self.folded:
                    diff.pop("status", None)
                if diff:
                    e = self.entry((obyekt, oid), "ozgartirish", obyekt, oid, nomi)
                    e["changes"].update(diff)

    def users(self):
        for kind, o in self.objs(models.User):
            st = sa_inspect(o)
            oid = st.dict.get("id")
            login = st.dict.get("login")
            keys = [k for k in _cols(st) if k not in _USER_HIDDEN]
            if kind == "new":
                e = self.entry(("foydalanuvchi", oid), "qoshish", "foydalanuvchi", oid, login)
                snap = _snapshot(st, keys)
                if not snap.get("parol_almashtirish"):
                    snap.pop("parol_almashtirish", None)
                e["changes"].update({k: (None, v) for k, v in snap.items()})
            elif kind == "deleted":
                e = self.entry(("foydalanuvchi", oid), "ochirish", "foydalanuvchi", oid, login)
                e["changes"].update({k: (v, None) for k, v in _snapshot(st, keys).items()})
            else:
                diff = _diff(st, keys)
                if "parol_almashtirish" in diff and bool(diff["parol_almashtirish"][0]) == bool(diff["parol_almashtirish"][1]):
                    diff.pop("parol_almashtirish")
                if "password_hash" in _diff(st, ["password_hash"]):
                    diff["parol"] = (_SECRET, _SECRET)
                t = _diff(st, ["totp_secret"]).get("totp_secret")
                if t and bool(t[0]) != bool(t[1]):
                    diff["ikki_bosqich_holat"] = (bool(t[0]), bool(t[1]))
                elif "zaxira_kodlar" in _diff(st, ["zaxira_kodlar"]) and st.dict.get("totp_secret")                         and not self.s.info.get("audit_off"):
                    diff["zaxira_kodlar_yangi"] = (None, True)
                if diff:
                    e = self.entry(("foydalanuvchi", oid), "ozgartirish", "foydalanuvchi", oid, login)
                    e["changes"].update(diff)

    def permissions(self):
        for kind, o in self.objs(models.Permission):
            d = sa_inspect(o).dict
            uid = d.get("user_id")
            if self.is_deleted(models.User, uid):
                continue
            changes = {}
            for action in models.PERM_ACTIONS:
                k = "can_" + action
                if kind == "new":
                    a, b = False, bool(d.get(k))
                elif kind == "deleted":
                    a, b = bool(d.get(k)), False
                else:
                    diff = _diff(sa_inspect(o), [k])
                    if k not in diff:
                        continue
                    a, b = (bool(x) for x in diff[k])
                if a != b:
                    changes[f"huquq:{d.get('page')}:{action}"] = (a, b)
            if changes:
                key = ("foydalanuvchi", uid)
                e = self.entries.get(key) or self.entry(key, "huquq", "foydalanuvchi", uid, self.user_login(uid))
                e["changes"].update(changes)

    def qiymatlar(self):
        for kind, o in self.objs(models.QurilmaQiymat):
            d = sa_inspect(o).dict
            qid, mid = d.get("qurilma_id"), d.get("maydon_id")
            if self.is_deleted(models.Qurilma, qid) or self.is_deleted(models.QurilmaMaydon, mid):
                continue
            if kind == "new":
                a, b = None, d.get("qiymat")
            elif kind == "deleted":
                a, b = d.get("qiymat"), None
            else:
                diff = _diff(sa_inspect(o), ["qiymat"])
                if "qiymat" not in diff:
                    continue
                a, b = diff["qiymat"]
            if (a or None) == (b or None):
                continue
            key = ("qurilma", qid)
            e = self.entries.get(key) or self.entry(key, "ozgartirish", "qurilma", qid, self.qurilma_nomi(qid))
            e["changes"]["m:" + self.maydon_nomi(mid)] = (a, b)

    def sozlamalar(self):
        changes = {}
        for kind, o in self.objs(models.Sozlama):
            st = sa_inspect(o)
            kalit = st.dict.get("kalit")
            default = models.SOZLAMA_DEFAULTS.get(kalit, "")
            if kind == "new":
                a, b = default, st.dict.get("qiymat")
            elif kind == "deleted":
                a, b = st.dict.get("qiymat"), default
            else:
                diff = _diff(st, ["qiymat"])
                if "qiymat" not in diff:
                    continue
                a, b = diff["qiymat"]
            if (a or "") == (b or ""):
                continue
            if kalit in _SECRET_SETTINGS:
                a, b = (_SECRET if a else ""), (_SECRET if b else "")
                if a == b:
                    a = "•"  # parol almashtirildi
            changes[kalit] = (a, b)
        if changes:
            e = self.entry(("sozlama", None), "ozgartirish", "sozlama", None, "Sozlamalar")
            e["changes"].update(changes)

    def collect(self) -> list:
        self.taqsimotlar()
        self.simple(models.Xodim, "xodim", lambda d: f"{d.get('tabel_raqami')} {d.get('ism_familiyasi')}")
        self.simple(models.Qurilma, "qurilma",
                    lambda d: f"{d.get('inventar_raqami')} ({d.get('turi')} {d.get('modeli')})")
        self.simple(models.QurilmaMaydon, "maydon", lambda d: d.get("nomi"))
        self.users()
        self.permissions()
        self.qiymatlar()
        self.sozlamalar()
        rows = []
        actor = actor_of(self.s)
        for key in self.order:
            e = self.entries[key]
            if not e["changes"] and e["amal"] not in ("qoshish", "ochirish"):
                continue
            ch = {k: [_jv(a), _jv(b)] for k, (a, b) in e["changes"].items()}
            rows.append(_row(self.s, e["amal"], e["obyekt"], e["obyekt_id"], e["nomi"], ch, actor))
        return rows


@event.listens_for(SessionLocal, "after_flush")
def _after_flush(session, flush_context):
    if session.info.get("audit_off"):
        return
    try:
        rows = _Collector(session).collect()
    except Exception:  # noqa: BLE001 — audit xatosi asosiy amalni to'xtatmasin
        log_.exception("Audit: o'zgarishlarni yig'ib bo'lmadi")
        return
    if rows:
        session.connection().execute(insert(models.AuditYozuv.__table__), rows)


# ---------- Ko'rsatish ----------
def field_label(key: str, translate) -> str:
    if key.startswith("m:"):
        return key[2:]
    if key.startswith("huquq:"):
        _, page, action = key.split(":", 2)
        return f"{translate(models.PAGE_LABELS.get(page, page))}: {translate(models.ACTION_LABELS.get(action, action))}"
    return translate(FIELD_LABELS.get(key, key))


def value_label(key: str, v, translate) -> str:
    if key in _FLAG_SETTINGS:
        return translate("Ha") if v == "1" else translate("Yo'q")
    if key == "ikki_bosqich" and not v:
        return translate("Ixtiyoriy")
    if v is None or v == "":
        return "—"
    if key == "ldap_rejim":
        return {"ad": "Active Directory", "ldap": "LDAP"}.get(v, v)
    if key == "zaxira_soat":
        return f"{v:0>2}:00"
    if key == "audit_saqlash_kun" and str(v) == "0":
        return translate("cheksiz")
    if key == "parol_muddat_kun" and str(v) == "0":
        return translate("muddatsiz")
    if key == "ikki_bosqich":
        return translate({"admin": "Adminlar uchun majburiy", "hamma": "Hamma uchun majburiy"}.get(v, v))
    if key == "tasdiq":
        return translate({"ilova": "Ilova kodi", "zaxira_kod": "Zaxira kod", "xato": "Noto'g'ri kod"}.get(v, v))
    if isinstance(v, bool):
        return translate("Ha") if v else translate("Yo'q")
    if key == "status":
        return translate(models.QURILMA_STATUS_LABELS.get(v, v))
    if key == "role":
        return translate({"admin": "Admin", "user": "Foydalanuvchi"}.get(v, v))
    if key == "auth_source":
        return {"local": translate("Mahalliy"), "ldap": "AD / LDAP"}.get(v, v)
    if key in ("vaqt",) or (isinstance(v, str) and len(v) == 19 and v[4] == "-" and v[10] == " "):
        try:
            return datetime.strptime(v, "%Y-%m-%d %H:%M:%S").strftime("%d.%m.%Y %H:%M:%S")
        except ValueError:
            return str(v)
    if isinstance(v, str) and len(v) == 10 and v[4] == "-" and v[7] == "-":
        try:
            return date.fromisoformat(v).strftime("%d.%m.%Y")
        except ValueError:
            return v
    return str(v)


def changes_list(raw: str | None, translate) -> list:
    """JSON -> [(maydon, eski, yangi), ...] ko'rinadigan matn bilan."""
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except ValueError:
        return [("", "", raw)]
    if not isinstance(data, dict):
        return [("", "", str(data))]
    out = []
    for k, pair in data.items():
        a, b = (pair + [None, None])[:2] if isinstance(pair, list) else (None, pair)
        out.append((field_label(k, translate), value_label(k, a, translate), value_label(k, b, translate)))
    return out
