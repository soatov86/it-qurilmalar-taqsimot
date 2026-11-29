from datetime import datetime

from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from .database import Base

# Qurilma turlari
DEVICE_TYPES = [
    "Notebook",
    "PC",
    "Printer",
    "Projector",
    "Skaner",
    "Boshqa",
]

# Qurilma statuslari
QURILMA_QAYTARILGAN = "qaytarilgan"
QURILMA_BERILGAN = "berilgan"
QURILMA_HISOB_CHIQARILGAN = "hisobdan_chiqarilgan"

QURILMA_STATUS_LABELS = {
    QURILMA_QAYTARILGAN: "Qaytarilgan",
    QURILMA_BERILGAN: "Berilgan",
    QURILMA_HISOB_CHIQARILGAN: "Hisobdan chiqarilgan",
}

# Ruhsat boshqariladigan sahifalar va ularning amallari
PERM_PAGES = ["dashboard", "xodimlar", "qurilmalar", "taqsimot", "tarix", "inventarizatsiya"]
PERM_ACTIONS = ["view", "add", "edit", "delete"]

# Har bir sahifada mavjud amallar
# - taqsimot (Qurilmalar statusi): faqat ko'rish (read-only)
# - tarix (Qurilmalar tarixi): ko'rish + qo'shish (berish/qaytarish/hisobdan chiqarish) + tahrirlash + o'chirish
PAGE_ACTIONS = {
    "dashboard": ["view"],
    "xodimlar": ["view", "add", "edit", "delete"],
    "qurilmalar": ["view", "add", "edit", "delete"],
    "taqsimot": ["view"],
    "tarix": ["view", "add", "edit", "delete"],
    # inventarizatsiya: ko'rish (natijalar), qo'shish (boshlash, ishtirokchilar, yakunlash), tahrirlash (skanerlash), o'chirish
    "inventarizatsiya": ["view", "add", "edit", "delete"],
}

PAGE_LABELS = {
    "dashboard": "Bosh sahifa",
    "xodimlar": "Xodimlar",
    "qurilmalar": "Qurilmalar",
    "taqsimot": "Qurilmalar statusi",
    "tarix": "Qurilmalar tarixi",
    "inventarizatsiya": "Inventarizatsiya",
}

# Sahifa -> URL (login keyingi yo'nalish uchun)
PAGE_PATHS = {
    "dashboard": "/dashboard",
    "xodimlar": "/xodimlar",
    "qurilmalar": "/qurilmalar",
    "taqsimot": "/taqsimot",
    "tarix": "/taqsimot/tarix",
    "inventarizatsiya": "/inventarizatsiya",
}

ACTION_LABELS = {
    "view": "Ko'rish",
    "add": "Qo'shish",
    "edit": "Tahrirlash",
    "delete": "O'chirish",
}

# Har bir (sahifa, amal) juftligi uchun aniqroq nomlar (bo'sh = odatiy ACTION_LABELS ishlatiladi)
ACTION_LABELS_OVERRIDES = {
    ("inventarizatsiya", "add"): "Boshlash va yakunlash",
    ("inventarizatsiya", "edit"): "Skanerlash",
}


def action_label(page: str, action: str) -> str:
    return ACTION_LABELS_OVERRIDES.get((page, action), ACTION_LABELS[action])


class User(Base):
    """Tizim foydalanuvchisi."""

    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    login = Column(String(50), unique=True, index=True, nullable=False)
    password_hash = Column(String(128), nullable=False)
    full_name = Column(String(150), default="")
    tabel_raqami = Column(String(20), nullable=True)
    telefon = Column(String(30), nullable=True)
    izoh = Column(Text, nullable=True)
    role = Column(String(20), default="user", nullable=False)  # admin | user
    # Kirish manbasi: local — tizimdagi parol, ldap — Active Directory / LDAP orqali
    auth_source = Column(String(10), default="local", nullable=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    updated_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    # ---- Xavfsizlik ----
    parol_ozgargan = Column(DateTime, default=datetime.now, nullable=True)               # parol oxirgi marta o'rnatilgan vaqt (muddat uchun)
    parol_almashtirish = Column(Boolean, default=False, nullable=True)  # keyingi kirishda parolni almashtirish shart
    sessiya_versiya = Column(Integer, default=0, nullable=False)   # oshirilsa — barcha ochiq sessiyalar bekor bo'ladi
    totp_secret = Column(String(64), nullable=True)                # ikki bosqichli kirish kaliti (bo'sh — o'chiq)
    totp_oxirgi = Column(Integer, nullable=True)                   # oxirgi qabul qilingan kod qadami (qayta ishlatishdan himoya)
    zaxira_kodlar = Column(Text, nullable=True)                    # bir martalik tiklash kodlari xeshlari (JSON)

    created_by_user = relationship("User", foreign_keys=[created_by], remote_side=[id])
    updated_by_user = relationship("User", foreign_keys=[updated_by], remote_side=[id])
    permissions = relationship(
        "Permission", back_populates="user", cascade="all, delete-orphan"
    )


class Permission(Base):
    """Foydalanuvchining sahifaga bo'lgan huquqlari."""

    __tablename__ = "permissions"
    __table_args__ = (UniqueConstraint("user_id", "page", name="uq_user_page"),)

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    page = Column(String(30), nullable=False, index=True)
    can_view = Column(Boolean, default=False, nullable=False)
    can_add = Column(Boolean, default=False, nullable=False)
    can_edit = Column(Boolean, default=False, nullable=False)
    can_delete = Column(Boolean, default=False, nullable=False)

    user = relationship("User", back_populates="permissions")


class Xodim(Base):
    """Xodim."""

    __tablename__ = "xodimlar"

    id = Column(Integer, primary_key=True, index=True)
    tabel_raqami = Column(String(4), unique=True, index=True, nullable=False)
    ism_familiyasi = Column(String(150), nullable=False)
    telefon = Column(String(30), nullable=True)
    bo_lim_kodi = Column(String(30), nullable=False)
    bo_lim_nomi = Column(String(150), nullable=False)
    izoh = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    updated_by = Column(Integer, ForeignKey("users.id"), nullable=True)

    created_by_user = relationship("User", foreign_keys=[created_by])
    updated_by_user = relationship("User", foreign_keys=[updated_by])
    taqsimotlar = relationship(
        "Taqsimot", back_populates="xodim", cascade="all, delete-orphan"
    )


class Qurilma(Base):
    """IT qurilma."""

    __tablename__ = "qurilmalar"

    id = Column(Integer, primary_key=True, index=True)
    turi = Column(String(50), nullable=False, index=True)
    modeli = Column(String(150), nullable=False)
    seria_raqami = Column(String(100), unique=True, index=True, nullable=False)
    inventar_raqami = Column(String(50), unique=True, index=True, nullable=False)
    berilgan_sana = Column(Date, nullable=True)  # foydalanishga berilgan sana
    status = Column(
        String(30), default=QURILMA_QAYTARILGAN, nullable=False, index=True
    )  # qaytarilgan | berilgan | hisobdan_chiqarilgan
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    updated_by = Column(Integer, ForeignKey("users.id"), nullable=True)

    created_by_user = relationship("User", foreign_keys=[created_by])
    updated_by_user = relationship("User", foreign_keys=[updated_by])
    taqsimotlar = relationship(
        "Taqsimot", back_populates="qurilma", cascade="all, delete-orphan"
    )
    qiymatlar = relationship(
        "QurilmaQiymat", back_populates="qurilma", cascade="all, delete-orphan", passive_deletes=True
    )


# Qo'shimcha maydon turlari
MAYDON_TURLARI = {"matn": "Matn", "sana": "Sana", "son": "Son"}


class QurilmaMaydon(Base):
    """Admin qo'shadigan qo'shimcha maydon (masalan: MAC manzil, IP, kafolat muddati)."""

    __tablename__ = "qurilma_maydonlari"

    id = Column(Integer, primary_key=True, index=True)
    nomi = Column(String(100), unique=True, nullable=False)
    turi = Column(String(10), default="matn", nullable=False)  # matn | sana | son
    tartib = Column(Integer, default=0, nullable=False)

    qiymatlar = relationship(
        "QurilmaQiymat", back_populates="maydon", cascade="all, delete-orphan", passive_deletes=True
    )


class QurilmaQiymat(Base):
    """Qurilmaning qo'shimcha maydondagi qiymati."""

    __tablename__ = "qurilma_qiymatlari"
    __table_args__ = (UniqueConstraint("qurilma_id", "maydon_id", name="uq_qurilma_maydon"),)

    id = Column(Integer, primary_key=True)
    qurilma_id = Column(Integer, ForeignKey("qurilmalar.id", ondelete="CASCADE"), nullable=False, index=True)
    maydon_id = Column(Integer, ForeignKey("qurilma_maydonlari.id", ondelete="CASCADE"), nullable=False, index=True)
    qiymat = Column(Text, nullable=True)  # sana — ISO (YYYY-MM-DD), son — matn ko'rinishida

    qurilma = relationship("Qurilma", back_populates="qiymatlar")
    maydon = relationship("QurilmaMaydon", back_populates="qiymatlar")


class Sozlama(Base):
    """Tizim sozlamalari (kalit -> qiymat): tashkilot nomi, QR manzili va h.k."""

    __tablename__ = "sozlamalar"

    kalit = Column(String(50), primary_key=True)
    qiymat = Column(Text, nullable=True)


# Sozlamalar va ularning standart qiymatlari
SOZLAMA_DEFAULTS = {
    "org_nomi": "",              # tashkilot nomi (dalolatnoma va yorliqlarda)
    "org_bolim": "",             # bo'lim (masalan, "Axborot texnologiyalari bo'limi")
    "shahar": "",                # dalolatnoma tuzilgan joy (masalan, "Toshkent sh.")
    "topshiruvchi_lavozim": "",  # IT tomondan imzolovchi lavozimi
    "topshiruvchi_fio": "",      # IT tomondan imzolovchi F.I.Sh.
    "tizim_manzili": "",         # QR kodlardagi manzil, masalan https://10.0.0.5 (bo'sh — joriy manzil)
    "logo": "",                  # DATA_DIR dagi logotip fayli nomi (masalan, logo.png)
    # ---- Active Directory / LDAP ----
    "ldap_yoqilgan": "",         # "1" — yoqilgan
    "ldap_rejim": "ad",          # ad — Active Directory, ldap — boshqa LDAP (OpenLDAP va h.k.)
    "ldap_server": "",           # ldap://dc1.example.local yoki ldaps://dc1.example.local (vergul bilan bir nechta)
    "ldap_domen": "",            # AD: example.local (UPN) yoki EXAMPLE (NetBIOS)
    "ldap_base_dn": "",          # qidiruv bazasi: DC=example,DC=local (AD'da bo'sh — domendan olinadi)
    "ldap_bind_dn": "",          # xizmat hisobi (ldap rejimida qidiruv uchun; bo'sh — anonim)
    "ldap_bind_parol": "",       # xizmat hisobi paroli
    "ldap_filtr": "",            # foydalanuvchi filtri; bo'sh — AD: sAMAccountName, LDAP: uid
    "ldap_guruh": "",            # faqat shu guruh a'zolari kira oladi (DN), bo'sh — hamma
    "ldap_starttls": "",         # "1" — ldap:// ulanishda StartTLS
    "ldap_sert_tekshir": "1",    # "1" — server sertifikatini tekshirish
    "ldap_avto": "1",            # "1" — birinchi kirganda foydalanuvchini avtomatik yaratish (huquqsiz)
    # ---- Zaxira nusxa va audit ----
    "zaxira_avto": "1",          # "1" — har kuni avtomatik zaxira nusxa
    "zaxira_soat": "2",          # shu soatdan keyin (0-23); server o'chiq bo'lsa — yoqilgandan keyin
    "zaxira_saqlash": "14",      # nechta avtomatik zaxira saqlanadi (eskilari o'chiriladi)
    "audit_saqlash_kun": "0",    # audit jurnali necha kun saqlanadi (0 — cheksiz)
    # ---- Xavfsizlik ----
    "parol_min_uzunlik": "8",    # parolning eng kam uzunligi
    "parol_harf_raqam": "1",     # "1" — harf ham, raqam ham bo'lishi shart
    "parol_katta_kichik": "",    # "1" — katta va kichik harf
    "parol_belgi": "",           # "1" — kamida bitta maxsus belgi
    "parol_muddat_kun": "0",     # necha kunda parolni almashtirish shart (0 — muddatsiz)
    "parol_kuchsiz_almashtir": "",  # "1" — parol talabga mos bo'lmasa, kirgandan so'ng almashtirish shart
    "ikki_bosqich": "",          # "" — ixtiyoriy, "admin" — adminlar uchun majburiy, "hamma" — hamma uchun
}

# Tashkilot sozlamalari formasi saqlaydigan kalitlar (logo va LDAP — alohida formalarda)
ORG_SOZLAMALAR = ["org_nomi", "org_bolim", "shahar", "topshiruvchi_lavozim", "topshiruvchi_fio", "tizim_manzili"]
LDAP_SOZLAMALAR = [k for k in SOZLAMA_DEFAULTS if k.startswith("ldap_")]
ZAXIRA_SOZLAMALAR = ["zaxira_avto", "zaxira_soat", "zaxira_saqlash", "audit_saqlash_kun"]
XAVFSIZLIK_SOZLAMALAR = ["parol_min_uzunlik", "parol_harf_raqam", "parol_katta_kichik", "parol_belgi",
                         "parol_muddat_kun", "parol_kuchsiz_almashtir", "ikki_bosqich"]


class AuditYozuv(Base):
    """Audit jurnali: kim, qachon, nimani o'zgartirgan.

    Foydalanuvchiga FK yo'q — foydalanuvchi o'chirilsa ham (yoki baza tiklansa ham) yozuv o'zgarmaydi;
    login yozuv paytidagi holatida saqlanadi. ozgarishlar — JSON: {"maydon": [eski, yangi], ...}.
    """

    __tablename__ = "audit_jurnali"
    __table_args__ = (
        Index("ix_audit_vaqt", "vaqt", "id"),
        Index("ix_audit_obyekt", "obyekt", "obyekt_id"),
    )

    id = Column(Integer, primary_key=True)
    vaqt = Column(DateTime, nullable=False)
    user_id = Column(Integer, nullable=True)
    user_login = Column(String(50), nullable=True)
    ip = Column(String(45), nullable=True)
    amal = Column(String(30), nullable=False, index=True)
    obyekt = Column(String(30), nullable=False)
    obyekt_id = Column(Integer, nullable=True)
    nomi = Column(String(300), nullable=True)
    ozgarishlar = Column(Text, nullable=True)


class Taqsimot(Base):
    """Qurilmaning xodimga berilishi (taqsimot)."""

    __tablename__ = "taqsimotlar"
    # Katta hajmda tezlik uchun indekslar (migrate_db ham mavjud bazaga qo'shadi)
    __table_args__ = (
        Index("ix_taqsimotlar_qurilma_vaqt", "qurilma_id", "vaqt", "id"),
        Index("ix_taqsimotlar_xodim", "xodim_id"),
        Index("ix_taqsimotlar_vaqt", "vaqt", "id"),
    )

    id = Column(Integer, primary_key=True, index=True)
    xodim_id = Column(Integer, ForeignKey("xodimlar.id"), nullable=True)
    qurilma_id = Column(Integer, ForeignKey("qurilmalar.id"), nullable=False)
    vaqt = Column(DateTime, nullable=False)  # so'nggi faoliyat vaqti (berilgan yoki qaytarilgan)
    izoh = Column(Text, nullable=True)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)  # berishni bajargan
    updated_by = Column(Integer, ForeignKey("users.id"), nullable=True)  # qaytarishni bajargan

    created_by_user = relationship("User", foreign_keys=[created_by])
    updated_by_user = relationship("User", foreign_keys=[updated_by])
    xodim = relationship("Xodim", back_populates="taqsimotlar")
    qurilma = relationship("Qurilma", back_populates="taqsimotlar")


# ---------- Inventarizatsiya ----------
INV_OCHIQ = "ochiq"
INV_YAKUNLANGAN = "yakunlangan"
INV_HOLAT_LABELS = {INV_OCHIQ: "Davom etmoqda", INV_YAKUNLANGAN: "Yakunlangan"}

# Qator natijasi (hisoblanadi): topildi / topilmadi (yakunlanguncha — kutilmoqda) / kutilmagan
INV_NATIJA_LABELS = {
    "topildi": "Topildi",
    "topilmadi": "Topilmadi",
    "kutilmoqda": "Kutilmoqda",
    "kutilmagan": "Ro'yxatda yo'q edi",
}


class Inventarizatsiya(Base):
    """Inventarizatsiya (qurilmalarni joyida tekshirish) — boshlanganda kutilgan qurilmalar ro'yxati olinadi."""

    __tablename__ = "inventarizatsiyalar"

    id = Column(Integer, primary_key=True, index=True)
    nomi = Column(String(150), nullable=False)
    izoh = Column(Text, nullable=True)
    holat = Column(String(20), default=INV_OCHIQ, nullable=False, index=True)
    boshlangan = Column(DateTime, nullable=False)
    yakunlangan = Column(DateTime, nullable=True)
    filtr = Column(Text, nullable=True)  # ro'yxat qanday tuzilgani (JSON: turlar, bo'lim, holat)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    updated_by = Column(Integer, ForeignKey("users.id"), nullable=True)

    created_by_user = relationship("User", foreign_keys=[created_by])
    updated_by_user = relationship("User", foreign_keys=[updated_by])
    qatorlar = relationship("InventarizatsiyaQator", back_populates="inventarizatsiya",
                            cascade="all, delete-orphan", passive_deletes=True)


class InventarizatsiyaQator(Base):
    """Inventarizatsiyadagi bitta qurilma: boshlangandagi holati (nusxa) va topilgani.

    Qurilma ma'lumotlari nusxalanadi — qurilma keyin o'zgartirilsa yoki o'chirilsa ham hisobot o'zgarmaydi.
    `kutilgan=False` — ro'yxatda yo'q edi, lekin skanerlandi (masalan, hisobdan chiqarilgan qurilma topildi).
    """

    __tablename__ = "inventarizatsiya_qatorlari"
    __table_args__ = (
        UniqueConstraint("inv_id", "qurilma_id", name="uq_inv_qurilma"),
        Index("ix_inv_qator_topildi", "inv_id", "topildi"),
    )

    id = Column(Integer, primary_key=True, index=True)
    inv_id = Column(Integer, ForeignKey("inventarizatsiyalar.id", ondelete="CASCADE"), nullable=False)
    qurilma_id = Column(Integer, ForeignKey("qurilmalar.id", ondelete="SET NULL"), nullable=True)
    inventar_raqami = Column(String(50), nullable=False)
    turi = Column(String(50), nullable=False)
    modeli = Column(String(150), nullable=False)
    seria_raqami = Column(String(100), nullable=False)
    status = Column(String(30), nullable=True)      # boshlangandagi status
    xodim = Column(String(200), nullable=True)      # boshlanganda kimda edi: "1234 Ism Familiya"
    bolim = Column(String(150), nullable=True)      # o'sha xodimning bo'limi
    kutilgan = Column(Boolean, default=True, nullable=False)
    topildi = Column(DateTime, nullable=True)
    topgan = Column(String(50), nullable=True)      # kim skanerladi (login)
    joy = Column(String(150), nullable=True)        # qayerda topildi (xona, qavat ...)

    inventarizatsiya = relationship("Inventarizatsiya", back_populates="qatorlar")


class InventarizatsiyaIshtirokchi(Base):
    """Inventarizatsiyada skanerlaydigan foydalanuvchilar. Hech kim tanlanmasa — skanerlash huquqi borlarning hammasi."""

    __tablename__ = "inventarizatsiya_ishtirokchilari"
    __table_args__ = (UniqueConstraint("inv_id", "user_id", name="uq_inv_ishtirokchi"),)

    id = Column(Integer, primary_key=True, index=True)
    inv_id = Column(Integer, ForeignKey("inventarizatsiyalar.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
