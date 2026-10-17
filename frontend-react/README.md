# Restaurant Management — React Frontend

The **only** frontend of the Restaurant Management System: a React 18 SPA built with Vite.
It consumes the existing Flask REST API (`/api/*`) with the same session-cookie authentication the backend has always used.

```
React (this app)
  ↓  fetch /api/* (session cookie, credentials: 'include')
Flask REST API  (backend/run.py, port 5000)
  ↓
PostgreSQL (restaurant_menu_db)
```

## Run

Requirements: Node.js (LTS) for the build toolchain, and the Flask backend running (`python backend/run.py`).

```powershell
cd frontend-react
npm install

# IMPORTANT: this project path contains "&", which breaks `npm run` on Windows
# (npm delegates to cmd.exe, which treats & as a command separator). Either:
#   a) run Vite directly:
node node_modules\vite\bin\vite.js dev      # dev server on http://localhost:5173
node node_modules\vite\bin\vite.js build    # production build → dist/
#   or b) once per machine, tell npm to use PowerShell as its script shell:
#      npm config set script-shell "C:\Program Files\PowerShell\7\pwsh.exe"
#      (then `npm run dev` / `npm run build` work normally)
```

In dev, Vite proxies `/api` and `/uploads` to `http://localhost:5000`, so every request stays same-origin and the Flask session cookie is always sent.

In production, Flask serves this app's compiled build (`dist/`) itself with an SPA history fallback — see `../SETUP.md`.

## Routes

| Area | Routes |
| ---- | ------ |
| Public | `/login`, `/register` |
| Admin | `/admin`, `/admin/restaurants`, `/admin/restaurants/add`, `/admin/restaurants/:id`, `/admin/restaurants/:id/add-user`, `/admin/restaurants/:id/delete`, `/admin/history`, `/admin/history/:id`, `/admin/customers`, `/admin/admins`, `/admin/admins/add`, `/admin/users`, `/admin/orders`, `/admin/info` |
| Restaurant | `/restaurant`, `/restaurant/menu`, `/restaurant/branches`, `/restaurant/users`, `/restaurant/branch-users`, `/restaurant/account`, `/restaurant/info`, `/restaurant/orders` |
| Branch | `/branch`, `/branch/orders/new`, `/branch/orders/in-progress`, `/branch/orders/completed`, `/branch/availability`, `/branch/tables`, `/branch/menu-preview`, `/branch/account` |
| Customer | `/customer`, `/customer/branches`, `/customer/resources`, `/customer/menu`, `/customer/cart`, `/customer/order-success`, `/customer/orders` |

## Architecture

- `src/api/client.js` — central API client (relative `/api` base, session-cookie auth).
- `src/api/endpoints.js` — the complete endpoint surface used by the app.
- `src/context/AuthContext.jsx` — session state via `/auth/me`; unified login; logout resets state. Nothing is stored in localStorage/sessionStorage.
- `src/context/PreferencesContext.jsx` — **per-user language & theme**, persisted to `/auth/preferences` (server-side, one row per account). Never stored in shared browser storage, so users never leak preferences to each other.
- `src/context/I18nContext.jsx` — `t()` + `<T k="key"/>`; EN/AR dictionaries in `src/i18n/translations.json` and `src/i18n/extra.json` are the single source of truth.
- `src/styles/imports.js` — imports the complete CSS design system (all styles live in `src/styles/`). One source of truth for styling and dark/light theming.
- `src/routes/guards.jsx` — role guards (ADMIN / PRIMARY_USER / BRANCH_USER / CUSTOMER) mirroring the backend decorators; server-provided redirects are mapped to React routes.
- Login/Register render **no** language/theme toggles, and all text is clean UTF-8.
