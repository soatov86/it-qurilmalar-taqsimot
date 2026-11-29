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
- **Handover acts** — a printable equipment handover / return act (or PDF via the browser) for
  any issue or return, or one act for all devices an employee holds; organization name,
  place and the IT signer are set in *Admin → Settings*; the text can be edited before printing
- **QR labels** — print labels (3 sizes) for one device or for the whole filtered list;
  scanning the large QR code with a phone opens the device card: details, who has it now, recent history.
  A small second QR marked "INV" holds only the inventory number, for other systems (1C, accounting)
  and scanners; it can be turned off on the labels page
- **Custom fields** — add your own device fields in *Admin → Settings* (text, date or number:
  MAC / IP address, warranty end, price, location…); they appear as filterable table columns,
  in the device form and card, and in Excel export / import
- **SQLite, PostgreSQL or MySQL/MariaDB** — one file out of the box, or a database server via
  `DATABASE_URL`; `copy_db.py` moves existing data; every test runs on all three in CI
- **Backups** — one click in *Admin → Backups*, plus an automatic daily backup; download, restore from
  the list or from an uploaded file (also across SQLite / PostgreSQL / MySQL)
- **Audit log** — who changed what and when, field by field (old → new value), plus sign-ins,
  imports, backups and restores; filterable, exportable to Excel, per-device history
- **Inventory check** — build the list of expected devices (by type, department, issued / in storage),
  then scan QR labels, inventory or serial numbers with a phone camera, a USB/Bluetooth scanner or by
  hand; see what was found, what is missing and what turned up unexpectedly; Excel report
- **Security** — CSRF protection on every form, password policy (length, letters and digits,
  case, special characters, expiry), forced change at next sign-in, **two-step sign-in** with
  an authenticator app and one-time backup codes (optional or required for admins / everyone),
  "sign out other devices"; changing a password closes the user's other sessions
- **Active Directory / LDAP sign-in** — employees use their domain password; optional allowed
  group; first-time users are created without permissions; local accounts keep working
- **Your organization** — logo (sidebar, sign-in page, acts), organization details, renaming or
  merging device types across all devices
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

<details>
<summary><b>Installing Docker</b> (click to expand)</summary>

**Windows 10/11 (64-bit) — Docker Desktop**

1. Make sure virtualization is enabled: *Task Manager → Performance → CPU → Virtualization: Enabled*
   (if not, enable Intel VT-x / AMD-V in BIOS/UEFI).
2. Install WSL 2 — in an **administrator** PowerShell, then restart the computer:
   ```powershell
   wsl --install
   ```
3. Install Docker Desktop — either download it from
   <https://docs.docker.com/desktop/setup/install/windows-install/> or run:
   ```powershell
   winget install -e --id Docker.DockerDesktop
   ```
   During setup leave **"Use WSL 2 instead of Hyper-V"** checked. Log out / restart when asked.
4. Start **Docker Desktop** from the Start menu and wait until it says *Engine running*.
   Optionally enable *Settings → General → Start Docker Desktop when you sign in* so the app
   comes back after a reboot (the container restarts by itself thanks to `restart: unless-stopped`).
5. Check in a new terminal:
   ```powershell
   docker --version
   docker compose version
   ```

**macOS — Docker Desktop**

Download the build for your chip (Apple silicon or Intel) from
<https://docs.docker.com/desktop/setup/install/mac-install/> (or `brew install --cask docker`),
drag it to *Applications*, start it and wait for *Engine running*. Check with `docker compose version`.

**Linux (Ubuntu, Debian, Fedora, …) — Docker Engine**

Docker Desktop is not needed on a server; install the engine with the Compose plugin:

```bash
curl -fsSL https://get.docker.com | sudo sh     # official install script
sudo usermod -aG docker $USER                   # run docker without sudo (log out and back in)
sudo systemctl enable --now docker              # start now and on every boot
docker compose version
```

Step-by-step instructions for each distribution: <https://docs.docker.com/engine/install/>.

**Common problems**

- *"WSL 2 installation is incomplete"* / *"Virtualization support not detected"* — repeat steps 1–2.
- *"docker: command not found"* right after install — open a new terminal (or log out and back in).
- *"permission denied … docker.sock"* on Linux — the `usermod` step above, then log in again.
- *"port is already allocated"* — another program uses the port: set `APP_PORT=8080`
  (or `HTTPS_PORT` / `HTTP_PORT`) in `.env` and run the `up` command again.
- Corporate proxy — *Docker Desktop → Settings → Resources → Proxies*.

</details>

**Ready-made image** (no download of the source, no build) — `ghcr.io/soatov86/it-qurilmalar-taqsimot`,
for `linux/amd64` and `linux/arm64`, rebuilt after every successful CI run on `main`:

```bash
docker run -d --name it-qurilmalar --restart unless-stopped \
  -p 8000:8000 -v it_data:/data -e ADMIN_PASSWORD=change-me \
  ghcr.io/soatov86/it-qurilmalar-taqsimot:latest      # http://localhost:8000
```

Update later: `docker pull ghcr.io/soatov86/it-qurilmalar-taqsimot:latest`, then remove and start the
container again with the same command — the data stays in the `it_data` volume.

**With Docker Compose** (from a clone of this repository):

```bash
git clone https://github.com/soatov86/it-qurilmalar-taqsimot.git
cd it-qurilmalar-taqsimot
docker compose pull && docker compose up -d   # ready-made image, http://localhost:8000 (admin / admin)
docker compose up -d --build                  # or build it yourself from the source
```

HTTPS on port 443 (port 80 redirects to HTTPS; a self-signed certificate is generated in the volume):

```bash
docker compose -f docker-compose.yml -f docker-compose.https.yml up -d
```

Image tags: `latest` (newest `main`), `sha-<commit>`, and `1.2.3` / `1.2` for release tags `v1.2.3`.

- Data (database, session key, certificates) lives in the `it_data` volume (`/data` in the
  container) and survives `docker compose down` and image rebuilds. Backup:
  `docker compose cp app:/data/it_hisobot.db ./backup.db`
- Settings come from `.env` next to the compose files: `ADMIN_PASSWORD`, `APP_PORT` (HTTP, default
  8000), `HTTPS_PORT` / `HTTP_PORT` (default 443 / 80), `SSL_HOSTS` — the server's IP/name to put in the
  self-signed certificate, e.g. `SSL_HOSTS=192.168.1.10`.
- Real certificate: put `server.crt` / `server.key` into `./certs` and uncomment the `SSL_CERT`,
  `SSL_KEY` and `volumes` lines in `docker-compose.https.yml`.
- Logs: `docker compose logs -f` · stop: `docker compose down` · update: `docker compose pull && docker compose up -d`
  (or `git pull` and `docker compose up -d --build` when building yourself).
- The container runs as a non-root user and has a health check (`docker ps` shows `healthy`).

### Database: SQLite, PostgreSQL or MySQL

By default everything is stored in one SQLite file (`it_hisobot.db`) — nothing to install, fine for
small and medium organizations. For many simultaneous users or a central database server, use
**PostgreSQL** (12+) or **MySQL 8 / MariaDB 10.5+**: create an empty database and set `DATABASE_URL` in `.env`:

```ini
DATABASE_URL=postgresql://it_user:password@127.0.0.1:5432/it_hisobot
DATABASE_URL=mysql://it_user:password@127.0.0.1:3306/it_hisobot     # or mariadb://...
```

Tables are created on the first start. MySQL/MariaDB: create the database with `CHARACTER SET utf8mb4`.

**Move existing data** (SQLite → PostgreSQL / MySQL) — stop the server, then:

```bash
python copy_db.py --to postgresql://it_user:password@127.0.0.1:5432/it_hisobot
```

It copies every table into the empty target database, checks that the row counts match and never
changes the source file (`--from` picks another source, `--force` overwrites a non-empty target).
Then set `DATABASE_URL` and start the server again. The session key and logo stay in `DATA_DIR`.

**Docker with PostgreSQL:**

```bash
docker compose -f docker-compose.yml -f docker-compose.postgres.yml up -d
```

Set `POSTGRES_PASSWORD` in `.env` before the first start. *Admin → Database* shows which database is in use.

### Backups and audit log

*Admin → Backups* makes a backup with one click; the list lets you download, restore or delete it.
Backups are gzip files (`it_zaxira_YYYYMMDD_HHMMSS_<kind>.json.gz`) in `DATA_DIR/backups`
(or `BACKUP_DIR`). They don't depend on the database type, so a SQLite backup can be restored into
PostgreSQL or MySQL and back. A backup holds every table and the logo, but not the session key.

- **Automatic backup**: one backup every day after the chosen hour (02:00 by default). If the
  computer is off at that time, it is made once the server starts. The newest 14 are kept (configurable);
  manual backups are never deleted. `AUTO_BACKUP=0` turns the background job off.
- **Restore** (from the list or an uploaded file): the current state is backed up first (`pre-restore`),
  then every table is replaced. All users are signed out. The audit log is kept and the
  backup's entries are merged into it.
- Keep copies on another disk too: set `BACKUP_DIR` to another drive or network share, or download them.
  The file contains password hashes and settings, so store it safely.

*Admin → Audit log* records every change with the old and new value of each field:
- employees and devices, including custom fields
- issue, return and write-off
- users and their permissions
- settings
- sign-ins, failed sign-ins and sign-outs
- Excel imports, as one summary entry
- backups, restores and SQL console changes

Filter by any column or export to Excel. *Device card → Change log* shows the history of one device.
Nobody, admins included, can edit the log through the app. Old entries can be removed automatically after N days
(default: keep forever).

### Inventory check

*Inventory check → New inventory check* builds the list of expected devices:
- every device on record, only those issued to employees, or only those in storage;
- optionally only certain types or one department.

Written-off devices are left out. The list is a snapshot: the device, its holder and the holder's
department at the start. Later edits don't change the report.

There are three ways to mark a device as found:
- **Scanner page** (*Scan*):
  - Type or scan the QR label, inventory number or serial number. A USB or Bluetooth scanner works like a keyboard.
  - Chrome and Edge on Android can also use the phone camera. The camera needs HTTPS.
  - An optional *location* (room, floor) is remembered between scans.
- **The phone's regular camera**: scanning a QR label opens the device card, which has a big *Found* button.
- A device that isn't on the list (added later, written off, another type) is still recorded as
  *not on the list*.

The results page shows found / not found / not on the list with filters and an Excel export.

Other actions:
- A mark can be undone.
- *Finish* closes the check, and it can be reopened.
- Only one check can be open at a time.
- Permissions (*Admin panel → Permissions → Inventory check*):
  - *View*: results and report.
  - *Start and finish*: start a check, choose who scans, finish and reopen.
  - *Scan*: mark devices as found.
  - *Delete*: delete a check.

  Someone with only *Scan* can open device cards to mark them.
- **Who scans**: when starting, or later on the results page, you can pick the participants. Then only
  they (and admins) can scan in that check. With nobody picked, everyone with *Scan* can.

### Security

- **Profile** (click your name at the bottom of the sidebar): change your password, turn on two-step
  sign-in, sign out other devices.
- **Password policy** (*Admin → Settings → Security*):
  - minimum length, default 8
  - letters and digits, on by default
  - upper and lower case, off by default
  - special characters, off by default
  - expiry in days
  - The login itself and very common passwords are always rejected.
  - The policy is checked when a password is set: in the profile, by an admin, or by Excel import.
  - Optionally, users whose current password doesn't meet the policy must change it at sign-in.
  - When an admin creates a user or resets a password, *Change password at next sign-in* is ticked by default.
- **Two-step sign-in (TOTP)**:
  - Works with Google Authenticator, Microsoft Authenticator, Aegis, 2FAS and other authenticator apps.
  - Setting it up gives 10 one-time backup codes for a lost phone.
  - It can be optional, required for admins, or required for everyone. Users who must have it set it up right after signing in.
  - An admin can reset it for a user (*Admin panel → 🛡*).
- **Sessions**: changing or resetting a password and resetting two-step sign-in close the user's other sessions.
- **CSRF protection** on every POST request:
  - Each form carries a token tied to the session.
  - The request's `Origin` / `Referer` must be this site.
  - Behind a reverse proxy that rewrites the `Host` header, list the public address in
    `CSRF_TRUSTED_ORIGINS`, for example `https://it.example.local`.

### Active Directory / LDAP sign-in

Employees can sign in with their Windows (domain) username and password.
Set it up in **Admin → Settings → Active Directory / LDAP**:

| Field | Active Directory example |
|---|---|
| Server address | `ldaps://dc1.example.local` (several: comma-separated) |
| Domain | `example.local` (or the NetBIOS name `EXAMPLE`) |
| Search base | empty — derived from the domain (`DC=example,DC=local`) |
| Allowed group | optional, e.g. `CN=IT-Equipment,OU=Groups,DC=example,DC=local` (nested groups count) |

- **Test** checks the values without saving; enter a test username/password to try a full sign-in.
- With *create automatically* on, a domain user who signs in for the first time gets an account
  **with no permissions** — an admin then grants them in *Permissions*. Admins can also add AD users
  by hand (*Sign-in method: Active Directory / LDAP*, no password).
- Local users (including `admin`) keep their own passwords, so you can't lock yourself out if the
  domain controller is down. Blocking a user in the admin panel works for AD users too.
- Use `ldaps://` (port 636) or StartTLS: plain `ldap://` sends passwords unencrypted. If the domain
  CA is not trusted by the server, untick *Verify the server certificate* (or install the CA).
- Other LDAP servers (OpenLDAP, FreeIPA…): choose *Other LDAP*, set the search base and a service
  account (Bind DN) used to look users up; the default filter is `(uid={login})`.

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
python test_akt_qr.py
python test_maydonlar.py
python test_ldap_unit.py
python test_ldap.py    # LDAP_URL=... bilan — haqiqiy LDAP server sinovi
python test_dbcompat.py
python test_audit_zaxira.py   # oxirida: bazani zaxiradan tiklaydi va sessiyalarni bekor qiladi
python test_xavfsizlik.py
python test_inventar.py
# PostgreSQL / MySQL: serverni va testlarni DATABASE_URL=... bilan ishga tushiring; test_copy_db.py — ko'chirish testi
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
- **Qabul qilish-topshirish dalolatnomasi** — har bir berish yoki qaytarish uchun chop etiladigan
  akt (brauzer orqali PDF ham), yoki xodimdagi barcha qurilmalar uchun bitta akt; tashkilot nomi,
  joy va IT tomondan imzolovchi *Admin → Sozlamalar* da beriladi; chop etishdan oldin matnni tahrirlash mumkin
- **QR yorliqlar** — bitta qurilma yoki filtrlangan butun ro'yxat uchun yorliqlar (3 xil o'lcham);
  telefonda katta QR skanerlansa, qurilma kartasi ochiladi: ma'lumotlari, hozir kimda, so'nggi harakatlar.
  "INV" belgili kichik ikkinchi QR'da faqat inventar raqami bor — boshqa tizimlar (1C, buxgalteriya) va
  skanerlar uchun; yorliqlar sahifasida o'chirib qo'yish mumkin
- **Qo'shimcha maydonlar** — *Admin → Sozlamalar* da qurilmalar uchun o'z maydonlaringiz (matn, sana
  yoki son: MAC / IP manzil, kafolat muddati, narxi, joylashuvi…); ular jadvalda filtrli ustun,
  formada, qurilma kartasida va Excel eksport / importda chiqadi
- **SQLite, PostgreSQL yoki MySQL/MariaDB** — standart holatda bitta fayl, yoki `DATABASE_URL` orqali
  baza serveri; `copy_db.py` mavjud ma'lumotni ko'chiradi; CI'da barcha testlar uchala bazada o'tadi
- **Zaxira nusxa** — *Admin → Zaxira nusxalar* da bir tugma bilan, hamda har kuni avtomatik; yuklab olish,
  ro'yxatdan yoki yuklangan fayldan tiklash (SQLite / PostgreSQL / MySQL o'rtasida ham)
- **Audit jurnali** — kim, qachon, nimani o'zgartirgani maydonma-maydon (eski → yangi qiymat), shuningdek
  kirishlar, import, zaxira va tiklash; filtr, Excel eksport, har bir qurilma tarixi
- **Inventarizatsiya** — kutilgan qurilmalar ro'yxati (turi, bo'lim, berilgan / omborda bo'yicha), so'ng
  QR yorliq, inventar yoki seria raqamini telefon kamerasi, USB/Bluetooth skaner yoki qo'lda skanerlash;
  nima topildi, nima yo'q va nima kutilmaganda chiqdi — ko'rinadi; Excel hisobot
- **Xavfsizlik** — barcha formalarda CSRF himoyasi, parol talablari (uzunlik, harf va raqam, katta-kichik
  harf, maxsus belgi, amal qilish muddati), keyingi kirishda majburiy almashtirish, telefondagi ilova va
  bir martalik zaxira kodlar bilan **ikki bosqichli kirish** (ixtiyoriy yoki adminlar / hamma uchun
  majburiy), "boshqa qurilmalardan chiqish"; parol almashtirilsa, boshqa sessiyalar yopiladi
- **Active Directory / LDAP orqali kirish** — xodimlar domen paroli bilan kiradi; ruxsat berilgan
  guruh (ixtiyoriy); birinchi kirganlar huquqsiz yaratiladi; mahalliy hisoblar ishlayveradi
- **Tashkilotingizga moslash** — logotip (yon panel, kirish sahifasi, dalolatnoma), tashkilot
  ma'lumotlari, qurilma turlarini barcha qurilmalarda qayta nomlash yoki birlashtirish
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

Tayyor image (manba kodni yuklab olish va build shart emas) — `ghcr.io/soatov86/it-qurilmalar-taqsimot`
(amd64 va arm64), `main` dagi har bir muvaffaqiyatli CI'dan keyin yangilanadi:

```bash
docker run -d --name it-qurilmalar --restart unless-stopped -p 8000:8000 -v it_data:/data -e ADMIN_PASSWORD=yangi-parol ghcr.io/soatov86/it-qurilmalar-taqsimot:latest
```

Repozitoriy nusxasi bilan (Docker Compose):

```bash
docker compose pull && docker compose up -d                                   # tayyor image, http://localhost:8000
docker compose up -d --build                                                  # yoki manba koddan o'zingiz qurish
docker compose -f docker-compose.yml -f docker-compose.https.yml up -d        # https, 443-port (80 -> 443)
```

Yangilash: `docker compose pull && docker compose up -d` (ma'lumotlar `it_data` volume'da qoladi).

Baza, sessiya kaliti va sertifikatlar `it_data` volume'ida (`/data`) saqlanadi — `docker compose down`
va qayta build'da yo'qolmaydi. Zaxira nusxa: `docker compose cp app:/data/it_hisobot.db ./backup.db`.
Sozlamalar compose fayllari yonidagi `.env` da: `ADMIN_PASSWORD`, `APP_PORT`, `HTTPS_PORT`, `HTTP_PORT`,
`SSL_HOSTS` (sertifikatga server IP'si, masalan `SSL_HOSTS=192.168.1.10`). Haqiqiy sertifikat uchun
`./certs` ga `server.crt` / `server.key` qo'yib, `docker-compose.https.yml` dagi izohli qatorlarni oching.
Loglar: `docker compose logs -f`, to'xtatish: `docker compose down`.

<details>
<summary><b>Docker'ni o'rnatish</b> (ochish uchun bosing)</summary>

**Windows 10/11 (64-bit) — Docker Desktop**

1. Virtualizatsiya yoqilganini tekshiring: *Task Manager → Performance (Производительность) → CPU →
   Virtualization: Enabled*. O'chiq bo'lsa, BIOS/UEFI'da Intel VT-x / AMD-V ni yoqing.
2. WSL 2 ni o'rnating — PowerShell'ni **administrator** sifatida oching, so'ng kompyuterni qayta yoqing:
   ```powershell
   wsl --install
   ```
3. Docker Desktop'ni o'rnating — <https://docs.docker.com/desktop/setup/install/windows-install/>
   sahifasidan yuklab oling yoki:
   ```powershell
   winget install -e --id Docker.DockerDesktop
   ```
   O'rnatishda **"Use WSL 2 instead of Hyper-V"** belgisini qoldiring. So'rasa, qayta kiring / qayta yoqing.
4. Start menyusidan **Docker Desktop** ni ishga tushiring va *Engine running* yozuvini kuting.
   Kompyuter yoqilganda avtomatik ishga tushishi uchun: *Settings → General → Start Docker Desktop
   when you sign in*. Konteynerning o'zi `restart: unless-stopped` tufayli qayta ishga tushadi.
5. Yangi terminalda tekshiring:
   ```powershell
   docker --version
   docker compose version
   ```

**macOS — Docker Desktop:** <https://docs.docker.com/desktop/setup/install/mac-install/> dan
protsessoringizga mos (Apple silicon yoki Intel) versiyani yuklab oling (yoki `brew install --cask docker`),
*Applications* ga ko'chiring, ishga tushiring va *Engine running* ni kuting.

**Linux (Ubuntu, Debian, Fedora, …) — Docker Engine** (serverda Docker Desktop kerak emas):

```bash
curl -fsSL https://get.docker.com | sudo sh     # rasmiy o'rnatish skripti
sudo usermod -aG docker $USER                   # sudo'siz ishlatish (chiqib, qayta kiring)
sudo systemctl enable --now docker              # hozir va har yoqilganda ishga tushadi
docker compose version
```

Har bir distributiv uchun batafsil: <https://docs.docker.com/engine/install/>.

**Ko'p uchraydigan muammolar**

- *"WSL 2 installation is incomplete"* / *"Virtualization support not detected"* — 1–2-qadamlarni takrorlang.
- O'rnatgandan keyin *"docker: command not found"* — yangi terminal oching (yoki qayta kiring).
- Linux'da *"permission denied … docker.sock"* — yuqoridagi `usermod` buyrug'i, so'ng qayta kiring.
- *"port is already allocated"* — port band: `.env` da `APP_PORT=8080` (yoki `HTTPS_PORT` / `HTTP_PORT`)
  bering va `up` buyrug'ini qayta ishga tushiring.
- Korporativ proksi — *Docker Desktop → Settings → Resources → Proxies*.

</details>

**Ma'lumotlar bazasi: SQLite, PostgreSQL yoki MySQL.** Standart holatda hamma narsa bitta SQLite
faylida (`it_hisobot.db`) — hech narsa o'rnatish shart emas. Ko'p foydalanuvchi bir vaqtda ishlasa yoki
markaziy baza serveri kerak bo'lsa — **PostgreSQL** (12+) yoki **MySQL 8 / MariaDB 10.5+**: bo'sh baza
yarating va `.env` da `DATABASE_URL` ni bering, masalan
`DATABASE_URL=postgresql://it_user:parol@127.0.0.1:5432/it_hisobot` (yoki `mysql://...`, `mariadb://...`).
Jadvallar birinchi ishga tushishda yaratiladi; MySQL/MariaDB bazasini `CHARACTER SET utf8mb4` bilan yarating.
Mavjud ma'lumotni ko'chirish (serverni to'xtatib): `python copy_db.py --to postgresql://...` — barcha
jadvallar bo'sh bazaga ko'chiriladi, qatorlar soni tekshiriladi, manba fayl o'zgarmaydi. So'ng
`DATABASE_URL` ni yozib, serverni qayta ishga tushiring. Docker'da PostgreSQL bilan:
`docker compose -f docker-compose.yml -f docker-compose.postgres.yml up -d` (oldin `.env` da `POSTGRES_PASSWORD`).

**Zaxira nusxa va audit jurnali.** *Admin → Zaxira nusxalar* da bir tugma bilan zaxira olinadi;
ro'yxatdan yuklab olish, tiklash va o'chirish mumkin. Fayllar `DATA_DIR/backups` (yoki `BACKUP_DIR`)
papkasida, bazaga bog'liq bo'lmagan formatda: SQLite zaxirasini PostgreSQL yoki MySQL'ga tiklash mumkin,
teskarisi ham.
- **Avtomatik zaxira:** har kuni belgilangan soatdan keyin bittadan, standart soat 02:00. Kompyuter o'sha
  paytda o'chiq bo'lsa, server ishga tushgach olinadi. Oxirgi 14 tasi saqlanadi, qo'lda olinganlari
  o'chirilmaydi.
- **Tiklash:** avval joriy holatning zaxirasi olinadi, keyin barcha jadvallar almashtiriladi va hamma
  tizimdan chiqariladi. Audit jurnali saqlanib qoladi.
- **Nusxalarni boshqa joyda ham saqlang:** `BACKUP_DIR` bilan boshqa disk yoki tarmoq papkasini bering.
  Faylda parol xeshlari bor, shuning uchun uni xavfsiz joyda saqlang.

*Admin → Audit jurnali* har bir o'zgarishni maydonma-maydon, eski va yangi qiymati bilan yozadi:
xodim, qurilma, berish/qaytarish, foydalanuvchi va huquqlar, sozlamalar, kirishlar, import, zaxira va
tiklash. Jurnal filtrlanadi va Excelga eksport qilinadi. *Qurilma kartasi → O'zgarishlar jurnali* bitta
qurilma tarixini ko'rsatadi.

**Inventarizatsiya.** *Inventarizatsiya → Yangi inventarizatsiya* kutilgan qurilmalar ro'yxatini tuzadi:
- hisobdagi barcha qurilmalar, faqat xodimlardagilar yoki faqat omborda turganlar;
- xohlasangiz faqat ayrim turlar yoki bitta bo'lim.

Hisobdan chiqarilganlar kirmaydi. Ro'yxat nusxa sifatida olinadi: qurilma, boshlanganda kimda ekani va
uning bo'limi. Keyingi o'zgarishlar hisobotni o'zgartirmaydi.

Qurilmani topildi deb belgilashning uch yo'li bor:
- **Skaner sahifasi** (*Skanerlash*):
  - QR yorliq, inventar yoki seria raqami kiritiladi. USB yoki Bluetooth skaner klaviatura kabi yozadi.
  - Android'dagi Chrome va Edge'da telefon kamerasi ham ishlaydi. Kamera uchun HTTPS kerak.
  - Ixtiyoriy *joy* (xona, qavat) eslab qolinadi.
- **Telefonning oddiy kamerasi:** QR yorliq skanerlansa, qurilma kartasi ochiladi va unda katta *Topildi* tugmasi bor.
- Ro'yxatda bo'lmagan qurilma (keyin qo'shilgan, hisobdan chiqarilgan, boshqa turdagi) ham yoziladi va
  *ro'yxatda yo'q edi* deb ko'rsatiladi.

Natijalar sahifasida topildi / topilmadi / ro'yxatda yo'q edi bo'yicha filtr va Excel eksport bor.

Boshqa amallar:
- Belgini bekor qilish mumkin.
- *Yakunlash* inventarizatsiyani yopadi, uni qayta ochish ham mumkin.
- Bir vaqtda faqat bitta inventarizatsiya ochiq bo'ladi.
- Huquqlar (*Admin panel → Huquqlar → Inventarizatsiya*):
  - *Ko'rish* — natijalar va hisobot.
  - *Boshlash va yakunlash* — boshlash, kim skanerlashini tanlash, yakunlash va qayta ochish.
  - *Skanerlash* — qurilmalarni topildi deb belgilash.
  - *O'chirish* — inventarizatsiyani o'chirish.

  Faqat *Skanerlash* huquqi bor xodim belgilash uchun qurilma kartasini ochadi.
- **Kim skanerlaydi:** boshlaganda yoki keyin natijalar sahifasida ishtirokchilarni tanlash mumkin. Shunda
  shu inventarizatsiyada faqat ular (va adminlar) skanerlaydi. Hech kim tanlanmasa, *Skanerlash* huquqi
  borlarning hammasi skanerlaydi.

**Xavfsizlik.**
- **Profil** (yon panel pastidagi ismingizni bosing): parolni almashtirish, ikki bosqichli kirishni yoqish,
  boshqa qurilmalardagi sessiyalarni yopish.
- **Parol talablari** (*Admin → Sozlamalar → Xavfsizlik*):
  - eng kam uzunlik, standart 8
  - harf va raqam, standart yoqilgan
  - katta va kichik harf, standart o'chiq
  - maxsus belgi, standart o'chiq
  - amal qilish muddati (kun)
  - Login va juda oddiy parollar har doim rad etiladi.
  - Talab parol o'rnatilganda tekshiriladi: profilda, admin tomonidan yoki Excel importida.
  - Xohlasangiz, joriy paroli talabga mos kelmaydigan foydalanuvchi kirganda uni almashtiradi.
  - Admin foydalanuvchi yaratganda yoki parolni yangilaganda *Keyingi kirishda parolni almashtirsin* standart belgilangan.
- **Ikki bosqichli kirish (TOTP):**
  - Google Authenticator, Microsoft Authenticator, Aegis, 2FAS va boshqa ilovalar bilan ishlaydi.
  - Yoqilganda telefon yo'qolgan holat uchun 10 ta bir martalik zaxira kod beriladi.
  - Ixtiyoriy, adminlar uchun yoki hamma uchun majburiy qilish mumkin. Majbur bo'lgan foydalanuvchi kirgandan so'ng avval uni sozlaydi.
  - Admin foydalanuvchining ikki bosqichli kirishini bekor qila oladi (*Admin panel → 🛡*).
- **Sessiyalar:** parol almashtirilsa yoki yangilansa va ikki bosqichli kirish bekor qilinsa,
  foydalanuvchining boshqa sessiyalari yopiladi.
- **CSRF himoyasi** barcha POST so'rovlarida ishlaydi:
  - Har bir formada sessiyaga bog'langan token bo'ladi.
  - So'rovning `Origin` / `Referer` manzili shu saytning o'zi bo'lishi kerak.
  - `Host` sarlavhasini o'zgartiradigan teskari proksi ortida tashqi manzilni `CSRF_TRUSTED_ORIGINS` ga
    yozing, masalan `https://it.example.local`.

**Active Directory / LDAP orqali kirish:** *Admin → Sozlamalar → Active Directory / LDAP* da
server (`ldaps://dc1.example.local`), domen (`example.local`) va ixtiyoriy ruxsat berilgan guruh (DN)
kiritiladi; **Tekshirish** tugmasi qiymatlarni saqlamasdan sinaydi. Domendan birinchi kirgan xodim
**huquqlarsiz** avtomatik yaratiladi — admin keyin huquq beradi (yoki admin AD foydalanuvchisini o'zi
qo'shadi: *Kirish manbasi: Active Directory / LDAP*, parolsiz). Mahalliy foydalanuvchilar (`admin`)
o'z paroli bilan kiraveradi — domen serveri ishlamasa ham tizimdan chetda qolmaysiz.
`ldaps://` (636-port) yoki StartTLS ishlating: `ldap://` parollarni shifrlanmay yuboradi.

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
