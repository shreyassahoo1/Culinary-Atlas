# Culinary Atlas

A relational database of Indian regional cuisines, recipes and heritage.
**React (Vite) → Flask REST API → MySQL 8.** The browser never talks to MySQL, and every dish detail comes from the
`culinary_atlas` database loaded from `Culinary_Atlas_Dataset_Updated_9_Tables.xlsx`.

```
culinary-atlas/
├── frontend/   React + Vite + React Router + lucide-react
├── backend/    Flask API (auth, profile, dishes), tests
├── database/   schema.sql, db_tools.py (setup / import / status / reset), the workbook, README
└── scripts/    run_ui_test.sh
```

## 1. Prerequisites
* Python 3.10+ · Node.js 18+ · MySQL Community Server 8.0.16+ (CHECK constraints need 8.0.16+)

## 2. Configure
```bash
cd backend
python -m venv .venv
source .venv/bin/activate            # Windows PowerShell:  .venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env                 # Windows:  copy .env.example .env
```
Edit `backend/.env`:
* `SECRET_KEY`: run `python -c "import secrets; print(secrets.token_hex(32))"` and paste the result.
* `DB_PASSWORD`: choose a password for the **application** MySQL account `atlas_app`.
* `DB_ADMIN_USER` / `DB_ADMIN_PASSWORD`: your MySQL admin login (e.g. `root`). Only the setup script and tests use it. The web app never does.

`.env` is git-ignored. Never commit it.

## 3. Create the database and import the Excel data
From the project root (`culinary-atlas/`), with the virtual environment active:
```bash
python database/db_tools.py setup     # creates DB, tables, audit triggers, least-privilege app account
python database/db_tools.py import    # loads the 7 subject sheets from database/data/*.xlsx
python database/db_tools.py status    # expect 30 / 30 / 30 / 46 / 162 / 30 / 30 rows, 0 users, 0 audit rows
```
Both commands are **non-destructive and re-runnable**: they never drop or truncate anything and never touch
`user_account` or `audit_log`, so registered users survive. The workbook's `USER_ACCOUNT` and `AUDIT_LOG` sheets are header-only and are not imported.
See `database/README.md` for details, including the guarded `reset` command.

## 4. Run
Terminal 1 (backend):
```bash
cd backend
python app.py                          # http://127.0.0.1:5000
```
Terminal 2 (frontend):
```bash
cd frontend
npm install
npm run dev                            # http://localhost:5173  (proxies /api to Flask)
```
Open **http://localhost:5173**.

## 5. Tests
```bash
# Backend: 47 tests against a throw-away database `culinary_atlas_test` built from the workbook
cd backend && python -m pytest tests -q

# UI journey (renders the real React app against a real Flask + MySQL): register, filter, view dish, logout, log back in
cd .. && bash scripts/run_ui_test.sh
```
The tests never touch your real `culinary_atlas` database (they create and drop `culinary_atlas_test`, which requires the admin credentials in `.env`).

## 6. How the important rules are enforced
| Rule | Where |
|---|---|
| Only the 30 dishes, no free text | `GET /api/dishes*` reads `dishes` from MySQL. The dropdown only *filters* that list. Detail lookup is by integer `dish_id` and unknown ids return 404. |
| Allergen **exclusion** (not just warning) | `backend/filtering.py`: SQL `NOT EXISTS` over `dish_ingredients → ingredients`, applied in the dish list, filtered list, dashboard suggestions **and** `GET /api/dishes/<id>` (403 "restricted" instead of details). The allergen always comes from the saved account, never from a request parameter. |
| Unclear allergen info | An ingredient that is blank or not a recognised label (e.g. "Check local allergen labelling") makes the dish "unverified": it is never shown as safe while an allergen filter is active. |
| Diet + allergen | ANDed. Diet uses `dishes.food_type` exactly as stored. |
| Accounts persist | `user_account` rows live in MySQL only. Registration `INSERT`s, profile edits `UPDATE` the same row, and nothing at startup creates, drops or truncates tables. |
| Passwords | bcrypt (cost 12). The DB `CHECK chk_user_hash` rejects non-bcrypt values. Hashes are never returned by the API. |
| Lockout | 5 consecutive wrong passwords lock the account for 15 minutes. A locked account refuses even the correct password. Unknown e-mail and wrong password give the same message. |
| CSRF / sessions | Session cookie is HttpOnly + SameSite=Lax, 30-minute lifetime. All POST/PUT calls need an `X-CSRF-Token` header. Session id is renewed at sign-in. |
| SQL injection | Every statement uses bound parameters. |
| Least privilege | `atlas_app` can SELECT the subject tables and SELECT/INSERT/limited UPDATE on `user_account`. It cannot DELETE anywhere, cannot edit dishes, and cannot touch `audit_log` (triggers write it). |
| Audit trail | Triggers on dishes, ingredients, dish_ingredients, recipes, heritage_notes, and on role/lock changes of `user_account`. The bulk import is deliberately not logged. |

## 7. Good to know
* **Vegan / Eggetarian:** the workbook contains no dish with these food types (23 Vegetarian, 7 Non-vegetarian), so choosing them correctly shows an empty result. The app does not re-classify dishes.
* **Allergen filter is deliberately strict:** while any allergen is selected, dishes that contain Coconut (allergen text "Check local allergen labelling") are hidden as unverified: Goan Fish Curry, Bisi Bele Bath, Puttu and Kadala Curry, Eromba, Dalma, Bhetki Paturi.
* This app does not guarantee medical safety. It says so on screen.
* Production: set `SESSION_COOKIE_SECURE=1`, serve over HTTPS, build the frontend with `npm run build` and serve `frontend/dist` behind the same origin as `/api`.
