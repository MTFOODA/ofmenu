# Restaurant Management System — Setup Guide (Windows)

Production-ready architecture: **Flask (Python) + PostgreSQL backend** with a
**React (Vite) SPA** that talks exclusively to the Flask API.

```text
React/Vite SPA (only frontend)
        │  JSON API, session-cookie auth
        ▼
Flask backend (API / auth / business logic)
        │  SQLAlchemy
        ▼
PostgreSQL
```

- **No legacy HTML/JS frontend** — Flask serves only the compiled React build, `/uploads`, and the JSON API
- **No localStorage/sessionStorage for application data** — language and theme are per-user, stored server-side
- **No hardcoded restaurant data** — everything lives in PostgreSQL
- Passwords hashed with Werkzeug (scrypt)
- Sessions via secure HTTP-only cookies

## Migration mechanisms (read this first)

| Mechanism | Use |
| --------- | --- |
| `database_full_migration.sql` (project root) | **Authoritative one-shot** full schema for a *fresh* database: all 41 app tables + `alembic_version`, deferred FKs, indexes, sequences, the 2 legacy admin rows (`omar`, `fooda`), Alembic head stamp `d4e5f6a7b8c9`, plus a self-verification block. |
| Alembic / Flask-Migrate (`backend/migrations/versions/*.py`) | Incremental upgrade path for an *existing* database: single linear head `d4e5f6a7b8c9` (`flask --app run.py db upgrade`). |

Both produce the exact same schema (verified: 512 columns, 123 indexes, 40 FKs).

> Never drop/recreate a database that holds data. `backend/setup.ps1` refuses to
> migrate a non-empty database below head — inspect and upgrade manually instead.

## 1. Required software (verified on this machine)

| Software | Verified | Notes |
| -------- | -------- | ----- |
| Python 3.11.9 | `C:\Users\moham\AppData\Local\Programs\Python\Python311\python.exe` | 3.10+ required |
| Node.js LTS 24.20.0 + npm 11.19.0 | `C:\Users\moham\nodejs\node-v24.20.0-win-x64` (added to **user** PATH) | build toolchain only; the running app needs no Node |
| PostgreSQL 18.6 | `C:\Program Files\PostgreSQL\18`, service `postgresql-x64-18` **Running** | 13+ required |

Install if missing: Python → https://www.python.org/downloads/ · Node.js LTS →
https://nodejs.org/ (or `winget install OpenJS.NodeJS.LTS`) · PostgreSQL →
https://www.postgresql.org/download/windows/ (or
`winget install PostgreSQL.PostgreSQL.17`). During PostgreSQL install set the
`postgres` password you will use in `DATABASE_URL`, then confirm the service is
**Running** (`services.msc` or `Get-Service -Name "postgresql*"`).

Also persist `psql` on PATH for new shells: add
`C:\Program Files\PostgreSQL\18\bin` to the user PATH.

### 2. PostgreSQL service setup

The app connects per `backend/.env` → `DATABASE_URL`, e.g.
`postgresql://USER:PASSWORD@localhost:5432/restaurant_menu_db`.
Verify connectivity first:

```powershell
$env:PGPASSWORD = 'postgres'
psql -U postgres -h localhost -c "SELECT version();"
```

If this fails, the service is stopped or the credentials/host/port are wrong.

## 3. Environment variable configuration

```powershell
cd backend
Copy-Item .env.example .env   # once only — .env is git-ignored and never overwritten by setup
```

Edit `backend/.env` (all required):

| Variable | Purpose |
| -------- | ------- |
| `DATABASE_URL` | `postgresql://USER:PASSWORD@localhost:5432/restaurant_menu_db` |
| `SECRET_KEY` | long random string |
| `ADMIN_MOHAMED_PASSWORD` / `ADMIN_OMAR_PASSWORD` | initial admin passwords (set in your own `.env`) |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` | Google Cloud Console → APIs & Services → Credentials (customer Google Sign-In; optional — password flows work without it) |

Secrets policy: `.env` files live in `.gitignore`, are never committed, never
printed in logs, never overwritten by scripts.

The frontend needs no build-time API URL: all calls use the relative base `/api`
(same-origin; Vite dev proxies to Flask, production is served by Flask).

## 4. Dependency installation

Backend (idempotent):

```powershell
# project root
C:\Users\moham\AppData\Local\Programs\Python\Python311\python.exe -m venv .venv   # first time only
.\.venv\Scripts\pip.exe install -r backend\requirements.txt
```

> `requirements.txt` pins `Flask-WTF==1.2.2` (imported by `app/__init__.py`) and
> `SQLAlchemy==2.0.54` (the 2.1 series changed the `postgresql://` default driver
> to psycopg3; this project is built on `psycopg2-binary`).

Frontend — use the existing lockfile (`npm ci`, not `npm install`):

```powershell
cd frontend-react
npm ci
npm install-scripts approve esbuild   # npm 11 blocks postinstall binaries until approved
```

## 5. Database creation

Create **only when missing** (never drop or touch an existing database):

```powershell
$env:PGPASSWORD = 'postgres'
psql -U postgres -h localhost -d postgres -c "CREATE DATABASE restaurant_menu_db;"
```

Skip if it already exists — inspect its schema/contents first.

## 6. Migration execution

### 6a. Fresh database (recommended path)

```powershell
$env:PGPASSWORD = 'postgres'
psql -v ON_ERROR_STOP=1 -U postgres -h localhost -d restaurant_menu_db `
  -f ..\database_full_migration.sql
```

`ON_ERROR_STOP=1` is mandatory: the migration must **fail loudly**, never
silently skip a statement. Expected result: `ALL VERIFICATION CHECKS PASSED` —
admin = 2, non-admin tables empty, 40 FKs, 42 PKs, 123 indexes, 41 sequences,
no enums/views/functions/triggers, Alembic head stamped `d4e5f6a7b8c9`.

> The file seeds the two legacy admin rows (`omar`, `fooda`) with stored hashes.
> Their live passwords are governed by §7 (`seed.py`), not by the SQL.

### 6b. Existing database

```powershell
cd backend
..\.venv\Scripts\flask.exe --app run.py db current   # where are we?
..\.venv\Scripts\flask.exe --app run.py db upgrade   # safe incremental upgrade to head
```

Confirm head afterwards: `SELECT version_num FROM alembic_version;` → `d4e5f6a7b8c9`.

## 7. Administrator initialization

```powershell
cd backend
..\.venv\Scripts\python.exe seed.py
```

`seed.py` is **idempotent**: it creates `mohamed`/`omar` when missing and only
corrects password/status when they differ from the environment values. It never
touches other accounts (`fooda` is preserved). Expected output:

```text
mohamed: CREATED (or: OK — already exists, no changes needed).
omar: UPDATED (or: OK — already exists, no changes needed).
--- VERIFICATION ---
mohamed: VERIFIED (status=ACTIVE)
omar: VERIFIED (status=ACTIVE)
Admin seeding complete.
```

Manual realignment (same policy, plus a `fooda`-untouched check):

```powershell
..\.venv\Scripts\python.exe reset_admin_passwords.py
```

## 8. Build the React frontend

```powershell
cd frontend-react
npm run build     # outputs to frontend-react/dist (Flask serves this directory)
```

Flask reads `frontend-react/dist` per request — **no server restart is needed**
after a rebuild. Node.js is only required for the build toolchain — the running
application needs no Node runtime.

## 9. Run the application

```powershell
cd backend
..\.venv\Scripts\python.exe run.py
```

Flask serves **both the API and the compiled React frontend** from the same origin:

- Application: `http://localhost:5000/` (redirects to `/login`)
- API: `http://localhost:5000/api/...`
- Health: `http://localhost:5000/api/health` → `{"status": "ok", "database": "connected"}`

Because the frontend and backend share one origin, the session cookie is always sent automatically — no CORS or cookie configuration issues.

> Do NOT open the app through `file://` or a separate static server; authentication requires the same-origin session cookie.

`run.py` binds `0.0.0.0:5000`.

### Application routes & backward-compatible redirects

Flask serves the compiled React build with an SPA history fallback, so every React route works on direct load and refresh:

| URL | Opens |
| --- | ----- |
| `/` | Redirects to `/login` |
| `/login`, `/register` | Login / registration pages |
| `/admin` | Admin panel |
| `/restaurant` | Restaurant dashboard (PRIMARY_USER) |
| `/branch` | Branch dashboard (BRANCH_USER) |
| `/customer` | Customer ordering area |

Old pre-React deep links (`/login/login.html`, `/login/register.html`, `/admin/admin_dashboard/admin.html`, `/dashboard/dashboard.html`, `/branch-dashboard/branch-dashboard.html`, `/restaurant-select/restaurant-select.html`) redirect straight to their React routes.

### Frontend development mode (optional)

```powershell
cd frontend-react
npm run dev       # Vite dev server on http://localhost:5173
```

The Vite dev server proxies `/api` and `/uploads` to Flask on port 5000, so the session cookie still works while developing.

### Access from a mobile device (VS Code Dev Tunnel)

Share **port 5000** through the VS Code Dev Tunnel, then open:

```
https://<dev-tunnel>-5000.euw.devtunnels.ms/
```

`run.py` already binds to `0.0.0.0:5000`, so the Dev Tunnel (and any device on your network) can reach the server. Every page, asset, and API call uses relative, same-origin URLs (`/api/...`), so nothing on the phone points back to `localhost` — authentication cookies work exactly as they do locally. VS Code Live Server / port 5500 is **not** used anymore.

## 10. Default accounts

| Role | Username | Password source |
| ---- | -------- | --------------- |
| Admin | mohamed | `ADMIN_MOHAMED_PASSWORD` env var (set in your own `.env`) |
| Admin | omar | `ADMIN_OMAR_PASSWORD` env var (set in your own `.env`) |
| Admin | fooda | Legacy account, password `123456` — **never changed** |

Restaurant users and customers are created through the application:
- Admins create restaurants + primary users in the Admin Panel.
- Primary users create branches, branch users, categories, items, VAT, tables.
- Customers self-register on the registration page.

## 11. Test execution (all from `backend/`)

| Command | Result on this machine |
| ------- | ---------------------- |
| `python tests/test_auth_flow.py` | 29 passed, 0 failed |
| `python tests/test_user_management.py` | 41 passed, 0 failed |
| `python tests/test_resource_flow.py` | 59 passed, 0 failed |
| `python tests/test_item_options.py` | 94 passed, 0 failed |
| `python tests/test_google_login.py` | 51 passed, 0 failed |
| `python final_verify.py` | compile ALL OK + 25 validators passed, 0 failed |
| `python _validate_full_migration.py` | exit 0 — “the full migration file matches the live schema exactly” |
| `node validate_frontend.mjs` (from `frontend-react/`) | 22 passed, 0 failed |

`tests/verify_dashboard_orders.py` needs populated business data (restaurant +
ACTIVE branch + items + branch-user) and therefore cannot run on a fresh
database. Create a restaurant and users through the UI first, then rerun it.

The two admin-password test fixtures read `ADMIN_OMAR_PASSWORD` from
`backend/.env` (fallback `change-me`); `fooda` still uses its legacy `123456`.
They were updated because of the mandated password for `omar` —
this tracks required configuration, not a hidden failure.

## 12. End-to-end flow

1. **Admin** logs in (`mohamed`) → creates Restaurant A + primary user.
2. **Primary user** logs in → adds restaurant info, creates Branch A/B, categories, items, sets VAT, creates branch users.
3. **Branch user** logs in → configures which master categories/items are available at their branch only.
4. **Customer** registers/logs in → selects restaurant → selects branch (auto if single) → sees only available menu → adds to cart → picks table → confirms order.
5. **Restaurant dashboard** shows pending orders with a red badge count → accepts order with ready time → customer sees live status updates.

## Data isolation guarantees

- Every authenticated request validates `restaurant_id`, `branch_id`, and `role` server-side.
- Users can never read or modify another restaurant's data, even by manipulating URLs or request bodies.
- Order totals are always computed server-side from current database prices; historical orders keep price snapshots.


| Symptom | Cause / fix |
| ------- | ----------- |
| `ModuleNotFoundError: flask_wtf` | `pip install -r backend/requirements.txt` (Flask-WTF is now pinned there) |
| `ModuleNotFoundError: No module named 'psycopg'` | SQLAlchemy ≥ 2.1 defaults `postgresql://` to psycopg3; the project pins `SQLAlchemy==2.0.54` — reinstall from `requirements.txt` |
| `psql: connection refused` / bad password | PostgreSQL service stopped or wrong credentials — see §§1–2 |
| `relation "alembic_version" does not exist` | Migration never ran on this database — see §6 |
| Migration reports `admin count = N, expected 2` | The file ran on a non-fresh database; use a fresh DB for init or `flask --app run.py db upgrade` on the existing one. Never drop a database holding data |
| `setup.ps1`: “DB is NOT empty, and NOT at head” | Non-empty DB below head. Upgrade manually; the script refuses destructive auto-migration |
| Admin login 401 for `omar` after a password change | Re-run `python seed.py` (it also corrects passwords, idempotently) |
| `npm ci` warns about `esbuild` install-scripts | `npm install-scripts approve esbuild` (npm 11 policy), then `npm run build` |
| `vite build` fails with esbuild errors | Same as above — the esbuild native binary was never downloaded |
| Google Sign-In button errors | `GOOGLE_CLIENT_ID/SECRET` (backend) or `VITE_GOOGLE_CLIENT_ID` (frontend) misconfigured, or a bad `id_token`. Password/customer flows are unaffected (bad tokens correctly return 401) |
| `verify_dashboard_orders.py` “found a branch-user … FAIL” | Needs populated business data — create a restaurant/users first, then rerun |
| Stale login loops after a rebuild | Hard-refresh (Flask sends `no-cache`/`no-store`, but proxies may cache `/assets/*`) |
| Forgot the DB password | Reset the `postgres` password, then update `DATABASE_URL` in `backend/.env` |

- Prints no secrets.

## 13. Common setup and database troubleshooting

`backend/setup.ps1` runs §§1–7 in order with the same safety rules used on this machine:

- Never overwrites an existing `.env`; refuses to run with missing keys.
- Creates the database **only if missing**; refuses to migrate a non-empty DB below head.
- Detects Node.js in common install locations when not on `PATH`.
- Prints no secrets.

```powershell
powershell -ExecutionPolicy Bypass -File backend\setup.ps1
```

- Never overwrites an existing `.env`; refuses to run with missing keys.
- Creates the database **only if missing**; refuses to migrate a non-empty DB below head.
- Detects Node.js in common install locations when not on `PATH`.
- Prints no secrets.
