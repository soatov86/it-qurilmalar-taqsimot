## What and why / Nima va nima uchun


## Checklist
- [ ] Tests pass locally (`test_full.py`, `test_rbac.py`, …) on a **copy** database
- [ ] New UI text is wrapped in `_()` / `t()` and translated in `app/i18n.py`
- [ ] Database changes include a migration step in `migrate_db()`
- [ ] No `*.db`, secrets or real personal data in the commit
