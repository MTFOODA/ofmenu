# Restaurant Management System

Production-ready restaurant ordering platform built with **Flask (Python) + PostgreSQL** and a **React (Vite)** frontend.

## Architecture

```
React/Vite SPA (only frontend)
        │  JSON API, session-cookie auth
        ▼
Flask backend (API / auth / business logic)
        │  SQLAlchemy
        ▼
PostgreSQL
```

- **Backend:** Python + Flask + SQLAlchemy + Flask-Migrate (see `backend/`)
- **Database:** PostgreSQL — the single source of truth for all application data
- **Frontend:** React 18 SPA built with Vite (`frontend-react/`); it talks to the Flask API exclusively through its API layer (`frontend-react/src/api/`)
- **No legacy HTML/JS frontend** — Flask serves only the compiled React build (`frontend-react/dist`), the `/uploads` directory, and the JSON API
- **No localStorage/sessionStorage for application data** — language and theme are per-user, stored server-side
- **No hardcoded restaurant data**
- **Passwords:** hashed with Werkzeug (PBKDF2-SHA256); never exposed through APIs or logs
- **Sessions:** secure HTTP-only cookies; every request is authorized server-side against `restaurant_id`, `branch_id`, and `role`

See [SETUP.md](SETUP.md) for installation and migration instructions.

## Roles & capabilities

| Role | Capabilities |
| ---- | ------------ |
| Admin (`mohamed`, `omar`) | Create restaurants + primary users, manage administrators |
| Primary restaurant user | Manage restaurant info, branches, users, master categories/items, VAT, tables, view/manage orders |
| Branch user | Enable/disable master categories & items for their branch only, manage branch orders |
| Customer | Register/login, browse restaurants/branches, order from available menus, track order status |

## Application routes (React SPA)

| Area | Routes |
| ---- | ------ |
| Public | `/login`, `/register` |
| Admin | `/admin`, `/admin/restaurants`, `/admin/restaurants/add`, `/admin/restaurants/:id`, `/admin/restaurants/:id/add-user`, `/admin/restaurants/:id/delete`, `/admin/history`, `/admin/history/:id`, `/admin/customers`, `/admin/admins`, `/admin/admins/add`, `/admin/users`, `/admin/orders`, `/admin/info` |
| Restaurant | `/restaurant`, `/restaurant/menu`, `/restaurant/branches`, `/restaurant/users`, `/restaurant/branch-users`, `/restaurant/account`, `/restaurant/info`, `/restaurant/orders` |
| Branch | `/branch`, `/branch/orders/new`, `/branch/orders/in-progress`, `/branch/orders/completed`, `/branch/availability`, `/branch/tables`, `/branch/menu-preview`, `/branch/account` |
| Customer | `/customer`, `/customer/branches`, `/customer/resources`, `/customer/menu`, `/customer/cart`, `/customer/order-success`, `/customer/orders` |

Flask serves the compiled React build with an SPA history fallback, so every application URL works on direct load and refresh. Old pre-React deep links (e.g. `/login/login.html`, `/dashboard/dashboard.html`) redirect straight to their React routes. All API calls and uploaded images are served by Flask on port `5000` with relative same-origin URLs, so the application also works from a mobile device through a VS Code Dev Tunnel: `https://<dev-tunnel>-5000.euw.devtunnels.ms/`.

## Data integrity highlights

- Every table has `id`, timestamps, and audit columns (`created_by`/`updated_by`) where applicable.
- Items must belong to a category of the same restaurant (validated server-side).
- Order totals are always computed server-side from current database prices and VAT.
- Historical orders keep name/price snapshots (`customer_order_items`), so menu changes never alter past orders.
- Order status lifecycle: `PENDING → ACCEPTED → PREPARING → READY → COMPLETED` (or `CANCELLED`), tracked in `order_status_history`.
- All sensitive operations are recorded in `audit_logs`.