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

Requires **Python 3.10+** ([python.org](https://www.python.org/downloads/) — on Windows tick
*"Add python.exe to PATH"*). Download the project with `git clone` or **Code → Download ZIP**.

**Windows** — double-click **`start.bat`** (or run it in a terminal):

```bat
git clone https://github.com/soatov86/it-qurilmalar-taqsimot.git
cd it-qurilmalar-taqsimot
start.bat
```

**Linux / macOS:**

```bash
git clone https://github.com/soatov86/it-qurilmalar-taqsimot.git
cd it-qurilmalar-taqsimot
./start.sh
```

The first run creates a virtual environment (`.venv`) and installs the dependencies
(internet needed once). Then open <http://127.0.0.1:8000> and sign in with **`admin` / `admin`**.

> ⚠️ **Change the default password right away** (*Admin panel → 🔑*), or set `ADMIN_PASSWORD`
> in `.env` before the first start.

| Task | Windows | Linux |
|---|---|---|
| Open to other computers on the network | `start.bat --host 0.0.0.0` | `./start.sh --host 0.0.0.0` |
| Another port | `start.bat --port 8080` | `./start.sh --port 8080` |
| **HTTPS on port 443** | `start-https.bat` | `./start.sh --ssl --host 0.0.0.0` |
| HTTPS + redirect port 80 → 443 | `start-https.bat --redirect-http` | `./start.sh --ssl --host 0.0.0.0 --redirect-http` |
| Run in the background | `python start_server.py [args]` | `python3 start_server.py [args]` |
| Stop the background server | `python stop_server.py` | `python3 stop_server.py` |
| All options | `start.bat --help` | `./start.sh --help` |

### HTTPS (SSL)

- `--ssl` starts HTTPS on port **443**. If no certificate is given, a **self-signed** one is
  created in `certs/` (valid for `localhost`, the computer name and its network IPs). Browsers
  will show a warning once — choose *Advanced → Proceed*.
- **Real certificate** (e.g. Let's Encrypt): `--cert fullchain.pem --key privkey.pem`
  or `SSL_CERT` / `SSL_KEY` in `.env`.
- On HTTPS the session cookie is marked `Secure`.
- **Linux, port 443/80 without root:** either run as a service (below — the unit grants
  `CAP_NET_BIND_SERVICE`) or allow Python once:
  `sudo setcap 'cap_net_bind_service=+ep' $(readlink -f .venv/bin/python)`.
  On Windows no extra permission is needed (allow the port in Windows Firewall if asked).

### Docker

Requires Docker with Compose v2.24+ (Docker Desktop on Windows/macOS, Docker Engine on Linux).

```bash
git clone https://github.com/soatov86/it-qurilmalar-taqsimot.git
cd it-qurilmalar-taqsimot
docker compose up -d --build                 # http://localhost:8000  (admin / admin)
```

HTTPS on port 443 (port 80 redirects to HTTPS; a self-signed certificate is generated in the volume):

```bash
docker compose -f docker-compose.yml -f docker-compose.https.yml up -d --build
```

- Data (database, session key, certificates) lives in the `it_data` volume (`/data` in the
  container) and survives `docker compose down` and image rebuilds. Backup:
  `docker compose cp app:/data/it_hisobot.db ./backup.db`
- Settings come from `.env` next to the compose files: `ADMIN_PASSWORD`, `APP_PORT` (HTTP, default
  8000), `HTTPS_PORT` / `HTTP_PORT` (default 443 / 80), `SSL_HOSTS` — the server's IP/name to put in the
  self-signed certificate, e.g. `SSL_HOSTS=192.168.1.10`.
- Real certificate: put `server.crt` / `server.key` into `./certs` and uncomment the `SSL_CERT`,
  `SSL_KEY` and `volumes` lines in `docker-compose.https.yml`.
- Logs: `docker compose logs -f` · stop: `docker compose down` · update: `git pull` then the `up` command again.
- The container runs as a non-root user and has a health check (`docker ps` shows `healthy`).

### Settings (`.env`)

Copy `.env.example` to `.env` and edit: `HOST`, `PORT`, `SSL`, `SSL_CERT`, `SSL_KEY`,
`REDIRECT_HTTP`, `ADMIN_PASSWORD`, `DATA_DIR`, `DB_PATH`, `SSL_HOSTS`, … Command-line options override `.env`.

### Run as a service (auto-start)

**Linux (systemd):** see [`deploy/it-qurilmalar.service`](deploy/it-qurilmalar.service) — the
file contains step-by-step install commands. Logs: `journalctl -u it-qurilmalar -f`.

**Windows (Task Scheduler):** run `start.bat` once (to create `.venv`), then in an
**administrator** terminal inside the project folder:

```bat
schtasks /Create /TN "IT Qurilmalar" /SC ONSTART /RU SYSTEM /F /TR "\"%CD%\.venv\Scripts\python.exe\" \"%CD%\run.py\""
```

The task reads its settings from `.env`. Remove it with `schtasks /Delete /TN "IT Qurilmalar" /F`.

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

**Python 3.10+** kerak ([python.org](https://www.python.org/downloads/) — Windows'da o'rnatishda
*"Add python.exe to PATH"* belgisini qo'ying). Loyihani `git clone` yoki **Code → Download ZIP** orqali yuklab oling.

- **Windows:** **`start.bat`** ni ikki marta bosing.
- **Linux / macOS:** terminalda `./start.sh`

Birinchi marta virtual muhit (`.venv`) yaratiladi va kutubxonalar o'rnatiladi (bir marta internet kerak).
So'ng brauzerda oching: <http://127.0.0.1:8000> — login **`admin`**, parol **`admin`**.

> ⚠️ **Parolni darhol almashtiring** (*Admin panel → 🔑*) yoki birinchi ishga tushirishdan oldin
> `.env` faylida `ADMIN_PASSWORD` ni bering.

| Vazifa | Windows | Linux |
|---|---|---|
| Tarmoqdagi boshqa kompyuterlar uchun ochish | `start.bat --host 0.0.0.0` | `./start.sh --host 0.0.0.0` |
| Boshqa port | `start.bat --port 8080` | `./start.sh --port 8080` |
| **HTTPS, 443-port** | `start-https.bat` | `./start.sh --ssl --host 0.0.0.0` |
| HTTPS + 80-portdan 443 ga yo'naltirish | `start-https.bat --redirect-http` | `./start.sh --ssl --host 0.0.0.0 --redirect-http` |
| Fon rejimida ishga tushirish | `python start_server.py [argumentlar]` | `python3 start_server.py [argumentlar]` |
| Fon rejimidagi serverni to'xtatish | `python stop_server.py` | `python3 stop_server.py` |
| Barcha imkoniyatlar | `start.bat --help` | `./start.sh --help` |

**HTTPS:** `--ssl` bilan server 443-portda ishlaydi. Sertifikat berilmasa, `certs/` papkasida
**o'z-o'zidan imzolangan** sertifikat avtomatik yaratiladi — brauzer bir marta ogohlantiradi
(*Kengaytirilgan → Saytga o'tish*). Haqiqiy sertifikat (masalan, Let's Encrypt):
`--cert fullchain.pem --key privkey.pem` yoki `.env` dagi `SSL_CERT` / `SSL_KEY`.
Linux'da 443-portni root'siz ochish uchun xizmat sifatida ishga tushiring yoki bir marta:
`sudo setcap 'cap_net_bind_service=+ep' $(readlink -f .venv/bin/python)`.

**Docker:** (Docker Compose v2.24+ kerak)

```bash
docker compose up -d --build                                                     # http://localhost:8000
docker compose -f docker-compose.yml -f docker-compose.https.yml up -d --build   # https, 443-port (80 -> 443)
```

Baza, sessiya kaliti va sertifikatlar `it_data` volume'ida (`/data`) saqlanadi — `docker compose down`
va qayta build'da yo'qolmaydi. Zaxira nusxa: `docker compose cp app:/data/it_hisobot.db ./backup.db`.
Sozlamalar compose fayllari yonidagi `.env` da: `ADMIN_PASSWORD`, `APP_PORT`, `HTTPS_PORT`, `HTTP_PORT`,
`SSL_HOSTS` (sertifikatga server IP'si, masalan `SSL_HOSTS=192.168.1.10`). Haqiqiy sertifikat uchun
`./certs` ga `server.crt` / `server.key` qo'yib, `docker-compose.https.yml` dagi izohli qatorlarni oching.
Loglar: `docker compose logs -f`, to'xtatish: `docker compose down`.

**Sozlamalar:** `.env.example` ni `.env` ga nusxalab tahrirlang (port, HTTPS, admin paroli, baza yo'li).

**Avtomatik ishga tushirish (xizmat):** Linux — [`deploy/it-qurilmalar.service`](deploy/it-qurilmalar.service)
(ichida o'rnatish buyruqlari bor); Windows — yuqoridagi inglizcha bo'limdagi `schtasks` buyrug'i.

`it_hisobot.db` bazasi, `.it_hisobot_secret` kaliti, `.env` va `certs/` git'ga **qo'shilmaydi**.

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
