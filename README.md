<div align="center">

# IT Qurilmalar Taqsimot Tizimi
### IT Equipment Distribution System

Track which laptops, PCs, printers and other IT equipment are issued to which employee —
with full history, permissions, Excel export and a UI in **Uzbek, Russian and English**.

[![CI](https://github.com/soatov86/it-qurilmalar-taqsimot/actions/workflows/ci.yml/badge.svg)](https://github.com/soatov86/it-qurilmalar-taqsimot/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

**[English](#english)** · **[O'zbekcha](#ozbekcha)**

![Dashboard](docs/screenshots/dashboard-dark.jpg)

</div>

---

## English

### Features

- **Employees & devices** — add, edit, delete, with per-column filters
- **Device status** — current state of every device: *issued*, *returned* or *written off*
- **Device history** — every issue / return / write-off is kept; a device written off by
  mistake can be restored
- **Excel export** — respects the current filters; 100 000 rows in ~2.5 s
- **Excel import** — employees, devices, users and device history (issue / return / write-off).
  Column headers may be in Uzbek, Russian or English; all rows are validated first and
  **nothing is changed if any row has an error**. A template can be downloaded from each page.
- **Users & permissions** — admin / user roles, view / add / edit / delete per page;
  users can be **blocked** (sign-in and open sessions stop immediately) and unblocked
- **Database console** (admins only) — browse and edit tables, run SQL
- **3 languages** — O'zbekcha, Русский, English (switch in one click)
- Light / dark theme, collapsible sidebar, mobile-friendly
- **Fast on large data** — server-side pagination and filtering, indexed queries
  (tested with 20 000 devices and 100 000 history records: pages open in < 0.7 s)

| Device history | Issuing a device |
|---|---|
| ![History](docs/screenshots/history-light.jpg) | ![New record](docs/screenshots/new-record-en.jpg) |

![Device status](docs/screenshots/status-en.jpg)

### Quick start

Requires **Python 3.10+**.

```bash
git clone https://github.com/soatov86/it-qurilmalar-taqsimot.git
cd it-qurilmalar-taqsimot
python -m pip install -r requirements.txt
python run.py
```

Open <http://127.0.0.1:8000> and sign in with **`admin` / `admin`**.

> ⚠️ **Change the default password right away** (*Admin panel → 🔑*), or set your own
> before the first start: `ADMIN_PASSWORD=YourStrongPassword python run.py`
> (PowerShell: `$env:ADMIN_PASSWORD="YourStrongPassword"; python run.py`).

The SQLite database (`it_hisobot.db`) and the session key (`.it_hisobot_secret`) are created
automatically on first start and are **never committed** to git.

Run in the background (Windows-friendly): `python start_server.py` / `python stop_server.py`.

### Tech stack

Python · FastAPI · SQLAlchemy 2 · SQLite · Jinja2 · vanilla JavaScript (no build step)

```
app/
  main.py        routes & JSON API (FastAPI)
  models.py      database models (SQLAlchemy)
  crud.py        data operations
  auth.py        login, sessions, scrypt password hashing, rate limiting
  i18n.py        translations (UZ / RU / EN)
  listing.py     server-side pagination & filters
  xlsx_fast.py   fast .xlsx writer for large exports
templates/       Jinja2 templates
static/          CSS & JavaScript
```

### Tests

The tests talk to a running server at `http://127.0.0.1:8000` and create/delete test records.
**Run them on a fresh or copied database, never on real data.**

```bash
python run.py            # terminal 1
python test_full.py      # terminal 2
python test_rbac.py
python test_page_perms.py
python test_tarix_perms.py
python test_unique.py
python test_import.py
python test_block_izoh.py
```

GitHub Actions runs the same suite on every push (Python 3.10, 3.12, 3.13).

### Contributing

Issues and pull requests are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md).
Translations and improvements to the Russian / English texts are especially appreciated.
Security problems: please report privately, see [SECURITY.md](SECURITY.md).

### License

[MIT](LICENSE) — free to use, modify and distribute.

---

## O'zbekcha

Tashkilotdagi IT qurilmalarni (noutbuk, kompyuter, printer va h.k.) xodimlarga berish,
qaytarib olish va hisobdan chiqarishni yurituvchi veb-ilova.

### Imkoniyatlar

- **Xodimlar va qurilmalar** — qo'shish, tahrirlash, o'chirish, har bir ustun bo'yicha filtr
- **Qurilmalar statusi** — har bir qurilmaning hozirgi holati: berilgan / qaytarilgan / hisobdan chiqarilgan
- **Qurilmalar tarixi** — barcha berish, qaytarish va hisobdan chiqarish yozuvlari;
  adashib hisobdan chiqarilgan qurilmani tiklash mumkin
- **Excel eksport** — joriy filtrlar bilan; 100 000 qator ~2.5 soniyada
- **Exceldan import** — xodimlar, qurilmalar, foydalanuvchilar va qurilmalar tarixi
  (berish / qaytarish / hisobdan chiqarish). Ustun nomlari o'zbek, rus yoki ingliz tilida
  bo'lishi mumkin; avval hamma qator tekshiriladi va **bitta xato bo'lsa ham hech narsa
  o'zgartirilmaydi**. Har bir sahifadan shablon yuklab olish mumkin.
- **Foydalanuvchilar va huquqlar** — admin / user rollari, har bir sahifa uchun alohida huquqlar;
  foydalanuvchini **bloklash** (tizimga kira olmaydi, ochiq sessiyasi ham to'xtaydi) va qayta faollashtirish
- **Ma'lumotlar bazasi boshqaruvi** (faqat admin) — jadvallarni ko'rish, tahrirlash, SQL so'rov
- **3 til** — O'zbekcha, Русский, English
- Yorug' / qorong'u tema, yig'iladigan yon panel, telefonga moslashgan dizayn
- **Katta hajmda tez** — 20 000 qurilma va 100 000 tarix yozuvida sahifalar 0.7 soniyadan tez ochiladi

### O'rnatish va ishga tushirish

**Python 3.10+** kerak.

```powershell
git clone https://github.com/soatov86/it-qurilmalar-taqsimot.git
cd it-qurilmalar-taqsimot
python -m pip install -r requirements.txt
python run.py
```

Brauzerda oching: <http://127.0.0.1:8000> — login **`admin`**, parol **`admin`**.

> ⚠️ **Parolni darhol almashtiring** (*Admin panel → 🔑*) yoki birinchi ishga tushirishda
> o'zingiz bering: `$env:ADMIN_PASSWORD="KuchliParol"; python run.py`

Fon rejimida: `python start_server.py` (ishga tushirish), `python stop_server.py` (to'xtatish).

`it_hisobot.db` bazasi va `.it_hisobot_secret` kaliti birinchi ishga tushirishda avtomatik
yaratiladi va git'ga **qo'shilmaydi**.

### Yangi til yoki matn qo'shish

Interfeysdagi barcha matnlar `app/i18n.py` dagi lug'atda (kalit — o'zbekcha matn).
Shablonlarda `{{ _("Matn") }}`, JavaScript'da `t("Matn")` ishlatiladi.
Tarjimasi yo'q matn o'zbekcha ko'rinadi.

### Hissa qo'shish

Xato topsangiz yoki taklifingiz bo'lsa — [Issue](https://github.com/soatov86/it-qurilmalar-taqsimot/issues)
oching yoki Pull Request yuboring. Batafsil: [CONTRIBUTING.md](CONTRIBUTING.md).
Xavfsizlik muammolari haqida yashirin xabar bering: [SECURITY.md](SECURITY.md).

### Litsenziya

[MIT](LICENSE) — bepul foydalanish, o'zgartirish va tarqatish mumkin.
