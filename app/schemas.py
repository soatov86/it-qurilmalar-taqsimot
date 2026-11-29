from pydantic import BaseModel, Field
from datetime import date, datetime
from typing import Optional

from .models import DEVICE_TYPES


# ---------- Xodim ----------
class XodimBase(BaseModel):
    tabel_raqami: str = Field(..., max_length=4)
    ism_familiyasi: str = Field(..., max_length=150)
    telefon: Optional[str] = Field(None, max_length=30)
    bo_lim_kodi: str = Field(..., max_length=30)
    bo_lim_nomi: str = Field(..., max_length=150)
    izoh: Optional[str] = Field(None, max_length=1000)


class XodimCreate(XodimBase):
    pass


class XodimUpdate(BaseModel):
    tabel_raqami: Optional[str] = Field(None, max_length=4)
    ism_familiyasi: Optional[str] = None
    telefon: Optional[str] = Field(None, max_length=30)
    bo_lim_kodi: Optional[str] = None
    bo_lim_nomi: Optional[str] = None
    izoh: Optional[str] = Field(None, max_length=1000)


# ---------- Qurilma ----------
class QurilmaBase(BaseModel):
    turi: str = Field(..., description="Qurilma turi")
    modeli: str = Field(..., max_length=150)
    seria_raqami: str = Field(..., max_length=100)
    inventar_raqami: str = Field(..., max_length=50)
    berilgan_sana: Optional[date] = None


class QurilmaCreate(QurilmaBase):
    pass


class QurilmaUpdate(BaseModel):
    turi: Optional[str] = None
    modeli: Optional[str] = None
    seria_raqami: Optional[str] = None
    inventar_raqami: Optional[str] = None
    berilgan_sana: Optional[date] = None


# ---------- Taqsimot ----------
class TaqsimotCreate(BaseModel):
    xodim_id: int
    qurilma_id: int
    vaqt: datetime
    izoh: Optional[str] = None


class TaqsimotQaytarish(BaseModel):
    vaqt: datetime
    izoh: Optional[str] = None


class TaqsimotEdit(BaseModel):
    """Tarix yozuvini to'liq tahrirlash (qurilma / xodim / vaqt / izoh / status)."""

    qurilma_id: Optional[int] = None
    xodim_id: Optional[int] = None
    vaqt: Optional[datetime] = None
    izoh: Optional[str] = None
    status: Optional[str] = None


# ---------- User (admin panel) ----------
class UserCreate(BaseModel):
    login: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=4, max_length=128)
    full_name: str = Field("", max_length=150)
    tabel_raqami: Optional[str] = Field(None, max_length=20)
    telefon: Optional[str] = Field(None, max_length=30)
    izoh: Optional[str] = Field(None, max_length=1000)
    role: str = Field("user", pattern="^(admin|user)$")


class UserUpdate(BaseModel):
    login: Optional[str] = Field(None, min_length=3, max_length=50)
    full_name: Optional[str] = Field(None, max_length=150)
    tabel_raqami: Optional[str] = Field(None, max_length=20)
    telefon: Optional[str] = Field(None, max_length=30)
    izoh: Optional[str] = Field(None, max_length=1000)
    role: Optional[str] = Field(None, pattern="^(admin|user)$")


class PasswordReset(BaseModel):
    password: str = Field(..., min_length=4, max_length=128)


# ---------- Statistika ----------
class Statistika(BaseModel):
    jami_qurilmalar: int
    band_qurilmalar: int
    bos_qurilmalar: int
    hisobdan_chiqarilgan: int
    jami_xodimlar: int
    faol_taqsimotlar: int
    qurilmalar_turi: list  # [(turi, son), ...]
    qurilmalar_bo_lim: list  # [(bo_lim_nomi, son), ...]
