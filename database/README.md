# Database

* `schema.sql` – the 9 tables from the Mid-Term Report (`CREATE TABLE IF NOT EXISTS`, safe to re-run).
* `db_tools.py` – command line helper (reads `backend/.env`):

| Command | What it does | Destructive? |
|---|---|---|
| `python database/db_tools.py setup` | Creates database, tables, audit triggers, and the `atlas_app` account (SELECT on subject tables; SELECT/INSERT/limited UPDATE on `user_account`) | No |
| `python database/db_tools.py import [--xlsx path]` | Upserts the 7 subject sheets from the workbook (`ON DUPLICATE KEY UPDATE`) in foreign-key order, in one transaction. Does not write audit rows | No |
| `python database/db_tools.py status` | Row counts | No |
| `python database/db_tools.py reset --i-understand-this-deletes-all-users` | Drops the whole database (**including every registered user**), asks you to type the database name, then rebuilds from the workbook | **Yes**, never called by the app |

Notes
* Flask never creates or alters tables on startup.
* Removing a row from the workbook and re-importing does not delete it from MySQL (upsert only).
* Creating triggers needs the admin account. If MySQL has binary logging on and you use a non-SUPER admin, set `log_bin_trust_function_creators=1`.
* If you maintain your own `security.sql` (stored procedures, per-role accounts), you can run it after `setup`. The app talks to the tables directly and does not depend on those procedures.
* Manual alternative to `import`: Workbench's Table Data Import Wizard works per sheet exported to CSV, but `db_tools.py import` is the supported path.
