#!/usr/bin/env python3
"""Culinary Atlas database tools.

    python database/db_tools.py setup     # non-destructive: create DB/tables/triggers/app user
    python database/db_tools.py import    # load the 7 subject sheets from the Excel workbook (upsert)
    python database/db_tools.py status    # row counts
    python database/db_tools.py reset     # DESTRUCTIVE, needs explicit confirmation (see --help)

`setup` and `import` never drop or truncate anything and never touch USER_ACCOUNT or
AUDIT_LOG rows, so registered users survive. Only `reset` is destructive, and the
application itself never calls it.

Settings are read from backend/.env (see backend/.env.example).
"""
import argparse
import os
import re
import sys
from pathlib import Path

import mysql.connector
import openpyxl

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCHEMA_FILE = HERE / "schema.sql"
DEFAULT_XLSX = HERE / "data" / "Culinary_Atlas_Dataset_Updated_9_Tables.xlsx"

# Subject sheets in foreign-key order. USER_ACCOUNT / AUDIT_LOG sheets are never imported.
SUBJECT_TABLES = {
    "states": ["state_id", "state_name", "capital", "primary_language", "geographic_region", "climate_profile"],
    "cuisines": ["cuisine_id", "cuisine_name", "state_id", "description", "staple_grain", "cooking_style"],
    "dishes": ["dish_id", "cuisine_id", "dish_name", "dish_category", "food_type", "traditional_occasion"],
    "ingredients": ["ingredient_id", "ingredient_name", "ingredient_category", "common_unit", "seasonality", "allergen_info"],
    "dish_ingredients": ["dish_id", "ingredient_id", "quantity", "unit", "preparation_form", "is_optional"],
    "recipes": ["recipe_id", "dish_id", "preparation_time", "cooking_time", "servings", "cooking_method"],
    "heritage_notes": ["heritage_id", "dish_id", "festival_or_occasion", "cultural_significance",
                       "traditional_serving", "source_name"],
}
ROW_KEY = {
    "dishes": "NEW.dish_id", "ingredients": "NEW.ingredient_id", "recipes": "NEW.recipe_id",
    "heritage_notes": "NEW.heritage_id", "dish_ingredients": "CONCAT(NEW.dish_id, '-', NEW.ingredient_id)",
}
AUDITED = ["dishes", "ingredients", "dish_ingredients", "recipes", "heritage_notes"]


# --------------------------------------------------------------------------- config
def load_env():
    try:
        from dotenv import load_dotenv
        load_dotenv(ROOT / "backend" / ".env")
    except ImportError:
        pass


def cfg(db_name=None):
    load_env()
    return {
        "host": os.getenv("DB_HOST", "127.0.0.1"),
        "port": int(os.getenv("DB_PORT", "3306")),
        "db": db_name or os.getenv("DB_NAME", "culinary_atlas"),
        "app_user": os.getenv("DB_USER", "atlas_app"),
        "app_password": os.getenv("DB_PASSWORD", ""),
        "admin_user": os.getenv("DB_ADMIN_USER", "root"),
        "admin_password": os.getenv("DB_ADMIN_PASSWORD", ""),
    }


def admin_connect(c, with_db=True):
    kw = dict(host=c["host"], port=c["port"], user=c["admin_user"], password=c["admin_password"],
              charset="utf8mb4", autocommit=True)
    if with_db:
        kw["database"] = c["db"]
    return mysql.connector.connect(**kw)


def valid_db_name(name):
    if not re.fullmatch(r"[A-Za-z0-9_]{1,64}", name):
        raise SystemExit(f"Invalid database name: {name!r}")
    return name


# --------------------------------------------------------------------------- schema
def schema_statements():
    text = SCHEMA_FILE.read_text(encoding="utf-8")
    text = "\n".join(l for l in text.splitlines() if not l.strip().startswith("--"))
    return [s.strip() for s in text.split(";") if s.strip()]


def trigger_statements():
    stmts = []
    for table in AUDITED:
        cols = SUBJECT_TABLES[table]
        obj = lambda ref: "JSON_OBJECT(" + ", ".join(f"'{c}', {ref}.{c}" for c in cols) + ")"
        for op, suffix in (("INSERT", "ins"), ("UPDATE", "upd"), ("DELETE", "del")):
            key = ROW_KEY[table].replace("NEW", "OLD" if op == "DELETE" else "NEW")
            old = obj("OLD") if op != "INSERT" else "NULL"
            new = obj("NEW") if op != "DELETE" else "NULL"
            name = f"trg_{table}_{suffix}"
            stmts.append(f"DROP TRIGGER IF EXISTS {name}")
            stmts.append(
                f"CREATE TRIGGER {name} AFTER {op} ON {table} FOR EACH ROW BEGIN "
                f"IF COALESCE(@audit_off, 0) = 0 THEN "
                f"INSERT INTO audit_log (table_name, operation, row_key, changed_by, db_role, old_data, new_data) "
                f"VALUES ('{table}', '{op}', {key}, COALESCE(@app_user, 'system'), "
                f"SUBSTRING_INDEX(USER(), '@', 1), {old}, {new}); END IF; END")
    # Account changes that matter for auditing: role, lock and unlock (never the password hash).
    acct = "JSON_OBJECT('user_id', {r}.user_id, 'email', {r}.email, 'role', {r}.role, " \
           "'failed_logins', {r}.failed_logins, 'locked_until', {r}.locked_until)"
    stmts.append("DROP TRIGGER IF EXISTS trg_user_account_upd")
    stmts.append(
        "CREATE TRIGGER trg_user_account_upd AFTER UPDATE ON user_account FOR EACH ROW BEGIN "
        "IF COALESCE(@audit_off, 0) = 0 AND (NOT (OLD.role <=> NEW.role) OR NOT (OLD.locked_until <=> NEW.locked_until)) THEN "
        "INSERT INTO audit_log (table_name, operation, row_key, changed_by, db_role, old_data, new_data) "
        f"VALUES ('user_account', 'UPDATE', NEW.user_id, COALESCE(@app_user, 'system'), SUBSTRING_INDEX(USER(), '@', 1), "
        f"{acct.format(r='OLD')}, {acct.format(r='NEW')}); END IF; END")
    return stmts


def apply_schema(conn):
    cur = conn.cursor()
    for s in schema_statements():
        cur.execute(s)
    cur.close()


def create_triggers(conn):
    cur = conn.cursor()
    for s in trigger_statements():
        cur.execute(s)
    cur.close()


def create_app_user(conn, c):
    """Least-privilege account used by Flask (never root, no DELETE anywhere)."""
    user, pw, db = c["app_user"], c["app_password"], c["db"]
    if user == c["admin_user"]:
        return "DB_USER equals the admin user: skipped creating a separate application account."
    if not pw:
        raise SystemExit("DB_PASSWORD is empty in backend/.env: set a password for the application account.")
    cur = conn.cursor()
    for host in ("localhost", "127.0.0.1"):
        cur.execute(f"CREATE USER IF NOT EXISTS %s@%s IDENTIFIED BY %s", (user, host, pw))
        cur.execute("ALTER USER %s@%s IDENTIFIED BY %s", (user, host, pw))
        for t in SUBJECT_TABLES:
            cur.execute(f"GRANT SELECT ON `{db}`.`{t}` TO %s@%s", (user, host))
        cur.execute(f"GRANT SELECT, INSERT ON `{db}`.`user_account` TO %s@%s", (user, host))
        cur.execute(f"GRANT UPDATE (display_name, diet_pref, avoid_allergen, failed_logins, locked_until, last_login_at) "
                    f"ON `{db}`.`user_account` TO %s@%s", (user, host))
    cur.close()
    return f"Application account '{user}' ready (SELECT on subject tables; SELECT/INSERT/limited UPDATE on user_account)."


def setup(c, quiet=False):
    valid_db_name(c["db"])
    conn = admin_connect(c, with_db=False)
    cur = conn.cursor()
    cur.execute(f"CREATE DATABASE IF NOT EXISTS `{c['db']}` CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci")
    cur.execute(f"USE `{c['db']}`")
    apply_schema(conn)
    create_triggers(conn)
    msg = create_app_user(conn, c)
    cur.close()
    conn.close()
    if not quiet:
        print(f"Database '{c['db']}' is ready (existing data untouched).")
        print(msg)


# --------------------------------------------------------------------------- import
def read_workbook(path):
    wb = openpyxl.load_workbook(path, data_only=True)
    data = {}
    for table, cols in SUBJECT_TABLES.items():
        sheet = next((ws for ws in wb.worksheets if ws.title.lower() == table), None)
        if sheet is None:
            raise SystemExit(f"Sheet for table {table.upper()} not found in {path}")
        rows = list(sheet.iter_rows(values_only=True))
        header = [str(h).strip() for h in rows[0]]
        if header != cols:
            raise SystemExit(f"{table.upper()} sheet columns {header} do not match expected {cols}")
        body = []
        for r in rows[1:]:
            if all(v is None for v in r):
                continue
            row = []
            for col, v in zip(cols, r):
                if isinstance(v, str):
                    v = v.strip() or None
                if col == "is_optional":
                    v = 1 if v in (True, 1, "TRUE", "True", "true", "Yes", "yes") else 0
                row.append(v)
            body.append(tuple(row))
        data[table] = body
    return data


def import_dataset(c, xlsx=DEFAULT_XLSX):
    data = read_workbook(xlsx)
    conn = admin_connect(c)
    cur = conn.cursor()
    cur.execute("SET @audit_off = 1")  # bulk load must not create audit rows
    conn.autocommit = False
    try:
        for table, cols in SUBJECT_TABLES.items():
            col_list = ", ".join(cols)
            ph = ", ".join(["%s"] * len(cols))
            updates = ", ".join(f"{col} = VALUES({col})" for col in cols)
            cur.executemany(f"INSERT INTO {table} ({col_list}) VALUES ({ph}) ON DUPLICATE KEY UPDATE {updates}", data[table])
            print(f"  {table:<17} {len(data[table]):>3} rows upserted")
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.execute("SET @audit_off = NULL")
        cur.close()
        conn.close()


def status(c):
    conn = admin_connect(c)
    cur = conn.cursor()
    for t in list(SUBJECT_TABLES) + ["user_account", "audit_log"]:
        cur.execute(f"SELECT COUNT(*) FROM {t}")
        print(f"  {t:<17} {cur.fetchone()[0]:>4}")
    cur.close()
    conn.close()


# --------------------------------------------------------------------------- destructive reset
def drop_database(c):
    conn = admin_connect(c, with_db=False)
    cur = conn.cursor()
    cur.execute(f"DROP DATABASE IF EXISTS `{valid_db_name(c['db'])}`")
    cur.close()
    conn.close()


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("setup", help="create database, tables, audit triggers and app account (non-destructive)")
    imp = sub.add_parser("import", help="load the Excel workbook into the 7 subject tables (non-destructive upsert)")
    imp.add_argument("--xlsx", default=str(DEFAULT_XLSX))
    sub.add_parser("status", help="show row counts")
    rst = sub.add_parser("reset", help="DESTRUCTIVE: drop the whole database, including all user accounts, then rebuild")
    rst.add_argument("--i-understand-this-deletes-all-users", action="store_true", dest="ack")
    args = p.parse_args()
    c = cfg()

    if args.cmd == "setup":
        setup(c)
    elif args.cmd == "import":
        print(f"Importing {args.xlsx} into '{c['db']}' ...")
        import_dataset(c, Path(args.xlsx))
        print("Done. USER_ACCOUNT and AUDIT_LOG were not touched.")
    elif args.cmd == "status":
        status(c)
    elif args.cmd == "reset":
        if not args.ack:
            raise SystemExit("Refusing to reset: pass --i-understand-this-deletes-all-users and type the database name.")
        typed = input(f"This permanently deletes database '{c['db']}' including ALL registered users.\n"
                      f"Type the database name to confirm: ")
        if typed.strip() != c["db"]:
            raise SystemExit("Name did not match. Nothing was changed.")
        drop_database(c)
        setup(c)
        import_dataset(c)
        print("Database rebuilt from the workbook. All previous user accounts are gone.")


if __name__ == "__main__":
    main()
