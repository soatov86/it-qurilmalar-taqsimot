# Contributing / Hissa qo'shish

Thank you for your interest! Contributions of any size are welcome — bug reports,
translations, documentation and code.

Loyihaga qiziqish bildirganingiz uchun rahmat! Xato haqida xabar, tarjima,
hujjat yoki kod — har qanday hissa qabul qilinadi.

## Getting started / Boshlash

```bash
git clone https://github.com/soatov86/it-qurilmalar-taqsimot.git
cd it-qurilmalar-taqsimot
python -m pip install -r requirements.txt
python run.py          # http://127.0.0.1:8000  (admin / admin)
```

## Workflow / Ish tartibi

1. Fork the repository and create a branch: `git checkout -b fix/short-description`
2. Make your change. Keep it focused — one fix or feature per pull request.
3. Run the tests against a running server (**use a fresh / copy database, not real data**):
   ```bash
   python run.py &            # in another terminal
   python test_full.py
   python test_rbac.py
   python test_page_perms.py
   python test_tarix_perms.py
   python test_unique.py
   ```
4. Open a pull request and describe *what* changed and *why*.

## Conventions / Qoidalar

- **Python:** follow the existing style (PEP 8, short functions, comments in Uzbek are fine).
- **UI text:** never hard-code visible text. Wrap it in `{{ _("...") }}` in templates
  or `t("...")` in JavaScript, and add RU/EN translations to `app/i18n.py`
  (the key is the Uzbek text).
- **Database changes:** add the column to `app/models.py` *and* a migration step in
  `migrate_db()` in `app/main.py`, so existing databases keep working.
- **Large data:** list pages are paginated on the server (`app/listing.py`).
  Don't send whole tables to the browser.
- **Never commit** `*.db` files, `.it_hisobot_secret`, logs or real personal data.

## Translations / Tarjimalar

Adding a new language: add its code to `LANGS` in `app/i18n.py` and a column to the
translation table. Pull requests that improve existing RU/EN translations are very welcome.
