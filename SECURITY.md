# Security Policy / Xavfsizlik siyosati

## Reporting a vulnerability / Zaiflik haqida xabar berish

Please **do not open a public issue** for security problems.
Use GitHub's private reporting instead:
**Security → Report a vulnerability** on this repository page.

Xavfsizlik muammolari haqida **ochiq issue yozmang** — repozitoriy sahifasidagi
**Security → Report a vulnerability** orqali yashirin xabar yuboring.

We aim to respond within 7 days.

## Deployment checklist / O'rnatishda tekshirish ro'yxati

- **Change the default password.** On first start an `admin` user is created with the
  password from the `ADMIN_PASSWORD` environment variable, or `admin` if it is not set.
  Change it immediately: *Admin panel → 🔑*.
- **Keep secrets private.** `.it_hisobot_secret` (session signing key) and `it_hisobot.db`
  are created automatically and are excluded by `.gitignore` — never publish them.
- **Use HTTPS** when the app is reachable from a network (e.g. behind nginx / Caddy).
  `run.py` binds to `127.0.0.1` by default.
- **The SQL console** (*Database → SQL query*) is available to admins only and can modify
  any data. Give the admin role only to trusted people.

## Built-in protections / Mavjud himoyalar

- Passwords hashed with **scrypt** (legacy SHA-256 hashes are upgraded on login)
- Signed, HTTP-only session cookies (`SameSite=Lax`, 8-hour lifetime)
- Login rate limiting (5 failed attempts per IP per 15 minutes)
- Role / per-page permission checks on every route
- Parameterised SQL everywhere (SQLAlchemy); open-redirect protection on `next` parameters
