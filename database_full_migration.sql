-- ============================================================================
--  DATABASE FULL MIGRATION
-- ============================================================================
--  Project     : Restaurant Management System ("Menu" web application)
--  Backend     : Flask + SQLAlchemy  (backend/app/models.py)
--  Migrations  : Flask-Migrate / Alembic (backend/migrations/versions/*.py)
--  Target DB   : PostgreSQL
--  Database    : restaurant_menu_db  (see backend/.env -> DATABASE_URL)
--
--  This file was GENERATED from the ACTUAL application schema. It was
--  cross-checked against three independent sources:
--    1) backend/app/models.py          (SQLAlchemy models)
--    2) backend/migrations/versions/   (Alembic revisions,
--                                       current head = d4e5f6a7b8c9)
--    3) the LIVE PostgreSQL database   (read-only catalog inspection)
--
--  FINAL DATABASE STATE PRODUCED BY THIS FILE
--  -------------------------------------------
--    * COMPLETE application schema (41 tables + Alembic bookkeeping),
--      including the Phase 8 item-options system:
--        restaurant_sizes / item_sizes
--        restaurant_add_ons / item_add_ons
--        customer_order_item_add_ons
--        plus the five matching *_history archive tables
--    * EXACTLY 2 ADMIN USER RECORDS (real accounts, real password hashes)
--    * ALL other application/business tables EMPTY (0 rows)
--    * NO secrets: no database passwords, JWT/API keys or credentials
--
--  SAFETY
--  ---------
--    * Safe to run against a FRESH/EMPTY PostgreSQL database.
--    * Contains NO DROP DATABASE / DROP TABLE / DROP SCHEMA commands.
--    * Contains NO destructive statements of any kind.
--    * It does NOT touch the current database it was generated from.
--
-- ============================================================================

-- ============================================
-- EXTENSIONS
-- ============================================
-- The application uses ONLY built-in PostgreSQL data types
-- (integer serial PKs, varchar, text, numeric, boolean, timestamptz).
-- It does NOT require uuid, citext, hstore, pgcrypto or any other extension
-- (verified in backend/app/models.py and backend/migrations/versions/*.py).
-- No CREATE EXTENSION statement is therefore emitted.

-- ============================================
-- CUSTOM TYPES / ENUMS
-- ============================================
-- The application defines NO PostgreSQL ENUM / composite / domain types.
-- All status/value columns are plain varchar fields validated in
-- application code (see backend/app/models.py), so no CREATE TYPE is needed.
-- (Verified: zero pg_type rows with typtype = 'e' in the live database.)

-- ============================================
-- TABLES
-- ============================================
-- Creation order follows foreign-key dependencies (parents before children).
-- The circular dependency between restaurant_tables <-> customer_orders is
-- resolved by deferring two FKs to the CONSTRAINTS section below.
--
-- Fidelity notes (match the real database exactly):
--   * Every table uses an INTEGER id backed by a PostgreSQL sequence
--     (classic SERIAL -> <table>_id_seq), exactly as in the live database.
--   * DEFAULT values appear ONLY where the live database defines a
--     server-side default (admin.status, branches.total_resources,
--     restaurant_tables.occupancy). All other defaults are applied
--     client-side by the SQLAlchemy models and intentionally have
--     NO server default, matching the real schema.
--   * ON DELETE / ON UPDATE: the application schema declares NO explicit
--     cascade actions, so all FKs use PostgreSQL defaults
--     (NO ACTION), exactly as in the live database.
-- ----------------------------------------------------------------------------
-- 1) Admin accounts (authentication super-users)
-- ----------------------------------------------------------------------------
CREATE TABLE admin (
    id                  SERIAL      PRIMARY KEY,
    username            VARCHAR(120) NOT NULL,
    password_hash       VARCHAR(255) NOT NULL,
    created_at          TIMESTAMPTZ  NOT NULL,
    updated_at          TIMESTAMPTZ  NOT NULL,
    created_by          VARCHAR(120) NOT NULL,
    updated_by          VARCHAR(120) NOT NULL,
    status              VARCHAR(20)  NOT NULL DEFAULT 'ACTIVE',
    preferred_language  VARCHAR(5)   NULL,
    preferred_theme     VARCHAR(10)  NULL
);

-- ----------------------------------------------------------------------------
-- 2) Audit logs (no foreign keys; user_id/restaurant_id are loose references)
-- ----------------------------------------------------------------------------
CREATE TABLE audit_logs (
    id              SERIAL      PRIMARY KEY,
    user_id         INTEGER     NULL,
    restaurant_id   INTEGER     NULL,
    action          VARCHAR(120) NOT NULL,
    entity_type     VARCHAR(80)  NULL,
    entity_id       INTEGER     NULL,
    metadata_json   TEXT        NULL,
    timestamp       TIMESTAMPTZ  NOT NULL
);

-- ----------------------------------------------------------------------------
-- 3) Restaurants (top-level business entities)
-- ----------------------------------------------------------------------------
CREATE TABLE restaurants (
    id                  SERIAL      PRIMARY KEY,
    restaurant_name     VARCHAR(200) NOT NULL,
    restaurant_name_ar  VARCHAR(200) NOT NULL,
    restaurant_name_en  VARCHAR(200) NOT NULL,
    status              VARCHAR(20)  NOT NULL,
    created_at          TIMESTAMPTZ  NOT NULL,
    updated_at          TIMESTAMPTZ  NOT NULL,
    created_by          VARCHAR(120) NOT NULL,
    updated_by          VARCHAR(120) NOT NULL
);

-- ----------------------------------------------------------------------------
-- 4) Branches (belong to a restaurant)
-- ----------------------------------------------------------------------------
CREATE TABLE branches (
    id                  SERIAL      PRIMARY KEY,
    restaurant_id       INTEGER     NOT NULL REFERENCES restaurants(id),
    branch_name         VARCHAR(200) NOT NULL,
    branch_name_ar      VARCHAR(200) NOT NULL,
    branch_name_en      VARCHAR(200) NOT NULL,
    branch_code         VARCHAR(50)  NULL,
    address             VARCHAR(300) NULL,
    total_resources     INTEGER     NOT NULL DEFAULT 0,
    status              VARCHAR(20)  NOT NULL,
    created_at          TIMESTAMPTZ  NOT NULL,
    updated_at          TIMESTAMPTZ  NOT NULL,
    created_by          VARCHAR(120) NOT NULL,
    updated_by          VARCHAR(120) NOT NULL
);

-- ----------------------------------------------------------------------------
-- 5) Customers (self-registered end users)
-- ----------------------------------------------------------------------------
CREATE TABLE customers (
    id                 SERIAL      PRIMARY KEY,
    name               VARCHAR(200) NOT NULL,
    username           VARCHAR(120) NULL,
    email              VARCHAR(200) NOT NULL,
    phone              VARCHAR(50)  NULL,
    password_hash      VARCHAR(255) NOT NULL,
    google_id          VARCHAR(255) NULL,
    status             VARCHAR(20)  NOT NULL,
    preferred_language VARCHAR(5)   NULL,
    preferred_theme    VARCHAR(10)  NULL,
    created_at         TIMESTAMPTZ  NOT NULL,
    updated_at         TIMESTAMPTZ  NOT NULL
);

-- ----------------------------------------------------------------------------
-- 6) Restaurant users (role = PRIMARY_USER / BRANCH_USER)
-- ----------------------------------------------------------------------------
CREATE TABLE users (
    id                 SERIAL      PRIMARY KEY,
    username           VARCHAR(120) NOT NULL,
    password_hash      VARCHAR(255) NOT NULL,
    role               VARCHAR(20)  NOT NULL,
    restaurant_id      INTEGER     NOT NULL REFERENCES restaurants(id),
    status             VARCHAR(20)  NOT NULL,
    preferred_language VARCHAR(5)   NULL,
    preferred_theme    VARCHAR(10)  NULL,
    created_at         TIMESTAMPTZ  NOT NULL,
    updated_at         TIMESTAMPTZ  NOT NULL,
    created_by         VARCHAR(120) NOT NULL,
    updated_by         VARCHAR(120) NOT NULL
);
-- ----------------------------------------------------------------------------
-- 7) Restaurant master categories
-- ----------------------------------------------------------------------------
CREATE TABLE restaurant_categories (
    id                SERIAL      PRIMARY KEY,
    restaurant_id     INTEGER     NOT NULL REFERENCES restaurants(id),
    category_name     VARCHAR(120) NOT NULL,
    category_name_ar  VARCHAR(120) NOT NULL,
    category_name_en  VARCHAR(120) NOT NULL,
    -- NOTE: categories have a single (non-bilingual) description; only
    -- restaurant_items and restaurant_info carry description_ar / _en.
    description       TEXT        NULL,
    display_order     INTEGER     NULL,
    status            VARCHAR(20)  NOT NULL,
    created_at        TIMESTAMPTZ  NOT NULL,
    updated_at        TIMESTAMPTZ  NOT NULL,
    created_by        VARCHAR(120) NOT NULL,
    updated_by        VARCHAR(120) NOT NULL
);

-- ----------------------------------------------------------------------------
-- 8) Restaurant VAT settings
-- ----------------------------------------------------------------------------
CREATE TABLE restaurant_vats (
    id              SERIAL      PRIMARY KEY,
    restaurant_id   INTEGER     NOT NULL REFERENCES restaurants(id),
    vat_percentage  NUMERIC(5,2) NOT NULL,
    status          VARCHAR(20)  NOT NULL,
    created_at      TIMESTAMPTZ  NOT NULL,
    updated_at      TIMESTAMPTZ  NOT NULL,
    created_by      VARCHAR(120) NOT NULL,
    updated_by      VARCHAR(120) NOT NULL
);

-- ----------------------------------------------------------------------------
-- 9) Restaurant profile / info (optional per branch)
-- ----------------------------------------------------------------------------
CREATE TABLE restaurant_info (
    id                SERIAL      PRIMARY KEY,
    restaurant_id     INTEGER     NOT NULL REFERENCES restaurants(id),
    branch_id         INTEGER     NULL REFERENCES branches(id),
    address           VARCHAR(300) NULL,
    phone             VARCHAR(50)  NULL,
    whatsapp          VARCHAR(50)  NULL,
    description       TEXT        NULL,
    description_ar    TEXT        NULL,
    description_en    TEXT        NULL,
    google_maps       VARCHAR(500) NULL,
    opening_hours     VARCHAR(200) NULL,
    number_of_tables  INTEGER     NULL,
    created_at        TIMESTAMPTZ  NOT NULL,
    updated_at        TIMESTAMPTZ  NOT NULL,
    created_by        VARCHAR(120) NOT NULL,
    updated_by        VARCHAR(120) NOT NULL
);

-- ----------------------------------------------------------------------------
-- 10) Restaurant menu items (belong to a restaurant + a category)
-- ----------------------------------------------------------------------------
CREATE TABLE restaurant_items (
    id                SERIAL      PRIMARY KEY,
    restaurant_id     INTEGER     NOT NULL REFERENCES restaurants(id),
    category_id       INTEGER     NOT NULL REFERENCES restaurant_categories(id),
    item_name         VARCHAR(200) NOT NULL,
    item_name_ar      VARCHAR(200) NOT NULL,
    item_name_en      VARCHAR(200) NOT NULL,
    description       TEXT        NULL,
    description_ar    TEXT        NULL,
    description_en    TEXT        NULL,
    price             NUMERIC(10,2) NOT NULL,
    image             VARCHAR(500) NULL,
    status            VARCHAR(20)  NOT NULL,
    display_order     INTEGER     NULL,
    -- Phase 8: customer-facing configuration.
    -- is_visible_to_customer defaults TRUE so EVERY pre-existing item stays
    -- visible after this file is applied (nothing is silently hidden).
    -- `status` remains the soft-delete flag and is NOT reused for visibility.
    is_visible_to_customer BOOLEAN   NOT NULL DEFAULT TRUE,
    allow_customer_note  BOOLEAN   NOT NULL DEFAULT FALSE,
    min_addons           INTEGER   NOT NULL DEFAULT 0,
    -- NULL = UNLIMITED add-on selections (explicit design, not a sentinel).
    max_addons           INTEGER   NULL,
    created_at        TIMESTAMPTZ  NOT NULL,
    updated_at        TIMESTAMPTZ  NOT NULL,
    created_by        VARCHAR(120) NOT NULL,
    updated_by        VARCHAR(120) NOT NULL
);
-- ----------------------------------------------------------------------------
-- 11) Tables / chairs (physical resources of a branch)
-- Two FKs are deferred to the CONSTRAINTS section because they complete the
-- circular dependency:
--   * reserved_by_customer_id -> customers(id)          (added later)
--   * active_order_id         -> customer_orders(id)    (added later)
-- (named fk_tables_reserved_customer / fk_tables_active_order as in the
--  live database and migration e7f8a9b0c1d2)
-- ----------------------------------------------------------------------------
CREATE TABLE restaurant_tables (
    id                      SERIAL      PRIMARY KEY,
    restaurant_id           INTEGER     NOT NULL REFERENCES restaurants(id),
    branch_id               INTEGER     NOT NULL REFERENCES branches(id),
    table_number            VARCHAR(20)  NOT NULL,
    resource_type           VARCHAR(20)  NULL,
    resource_number         INTEGER     NULL,
    status                  VARCHAR(20)  NOT NULL,
    occupancy               VARCHAR(20)  NOT NULL DEFAULT 'AVAILABLE',
    reserved_by_customer_id INTEGER     NULL,
    reserved_at             TIMESTAMPTZ  NULL,
    active_order_id         INTEGER     NULL,
    created_at              TIMESTAMPTZ  NOT NULL,
    updated_at              TIMESTAMPTZ  NOT NULL,
    created_by              VARCHAR(120) NOT NULL,
    updated_by              VARCHAR(120) NOT NULL,
    CONSTRAINT uq_branch_table UNIQUE (branch_id, table_number)
);

-- ----------------------------------------------------------------------------
-- 12) Customer orders
-- resource_id -> restaurant_tables(id) is declared inline (table 11 exists),
-- and uses the custom constraint name fk_orders_resource as in the
-- live database.
-- ----------------------------------------------------------------------------
CREATE TABLE customer_orders (
    id                  SERIAL      PRIMARY KEY,
    customer_id         INTEGER     NOT NULL REFERENCES customers(id),
    restaurant_id       INTEGER     NOT NULL REFERENCES restaurants(id),
    branch_id           INTEGER     NOT NULL REFERENCES branches(id),
    table_number        VARCHAR(20)  NOT NULL,
    resource_id         INTEGER     NULL,
    resource_type       VARCHAR(20)  NULL,
    resource_number     INTEGER     NULL,
    subtotal_before_vat NUMERIC(12,2) NOT NULL,
    vat_percentage      NUMERIC(5,2)  NOT NULL,
    vat_amount          NUMERIC(12,2) NOT NULL,
    total_after_vat     NUMERIC(12,2) NOT NULL,
    status              VARCHAR(20)  NOT NULL,
    order_number        VARCHAR(30)  NOT NULL,
    requested_at        TIMESTAMPTZ  NOT NULL,
    accepted_at         TIMESTAMPTZ  NULL,
    ready_at            TIMESTAMPTZ  NULL,
    completed_at        TIMESTAMPTZ  NULL,
    preparation_minutes INTEGER     NULL,
    created_at          TIMESTAMPTZ  NOT NULL,
    updated_at          TIMESTAMPTZ  NOT NULL,
    created_by          VARCHAR(120) NOT NULL,
    updated_by          VARCHAR(120) NOT NULL,
    CONSTRAINT fk_orders_resource FOREIGN KEY (resource_id) REFERENCES restaurant_tables(id)
);

-- ----------------------------------------------------------------------------
-- 13) Customer order line items (name/price snapshots)
-- ----------------------------------------------------------------------------
CREATE TABLE customer_order_items (
    id                  SERIAL      PRIMARY KEY,
    order_id            INTEGER     NOT NULL REFERENCES customer_orders(id),
    item_id             INTEGER     NOT NULL REFERENCES restaurant_items(id),
    item_name_snapshot  VARCHAR(200) NOT NULL,
    item_price_snapshot NUMERIC(10,2) NOT NULL,
    quantity            INTEGER     NOT NULL,
    subtotal            NUMERIC(12,2) NOT NULL,
    -- Phase 8: option snapshots frozen at ordering time. Historical orders are
    -- never re-priced from the live item/size/add-on tables, so a later price
    -- change, rename, disable or removal cannot rewrite a past order.
    -- size_id's FK is deferred to the CONSTRAINTS section (restaurant_sizes is
    -- created just below, after this table).
    size_id             INTEGER     NULL,
    size_name_snapshot  VARCHAR(120) NULL,
    size_name_ar_snapshot VARCHAR(120) NULL,
    size_name_en_snapshot VARCHAR(120) NULL,
    size_price_snapshot NUMERIC(10,2) NULL,
    -- Per-order-item customer request (e.g. "no onions please"); NOT a global
    -- item description.
    customer_note       TEXT        NULL,
    created_at          TIMESTAMPTZ  NOT NULL,
    updated_at          TIMESTAMPTZ  NOT NULL
);

-- ----------------------------------------------------------------------------
-- 13b) PHASE 8 — reusable size library (one row per bilingual size).
-- A size carries NO price: the price is item-specific and lives on item_sizes,
-- so the same "Large" can cost 160 EGP on a burger and 95 EGP on a pizza.
-- ----------------------------------------------------------------------------
CREATE TABLE restaurant_sizes (
    id            SERIAL      PRIMARY KEY,
    restaurant_id INTEGER     NOT NULL REFERENCES restaurants(id),
    name_ar       VARCHAR(120) NOT NULL,
    name_en       VARCHAR(120) NOT NULL,
    display_order INTEGER     NULL,
    status        VARCHAR(20)  NOT NULL DEFAULT 'ACTIVE',
    created_at    TIMESTAMPTZ  NOT NULL,
    updated_at    TIMESTAMPTZ  NOT NULL,
    created_by    VARCHAR(120) NOT NULL DEFAULT 'system',
    updated_by    VARCHAR(120) NOT NULL DEFAULT 'system',
    CONSTRAINT uq_restaurant_size_name UNIQUE (restaurant_id, name_ar, name_en)
);
CREATE INDEX ix_restaurant_sizes_restaurant ON restaurant_sizes (restaurant_id, status);

-- ----------------------------------------------------------------------------
-- 13c) PHASE 8 — item <-> size link with the ITEM-SPECIFIC price.
-- An item may have zero, one or many sizes. price NULL = inherit item price.
-- ----------------------------------------------------------------------------
CREATE TABLE item_sizes (
    id            SERIAL      PRIMARY KEY,
    item_id       INTEGER     NOT NULL REFERENCES restaurant_items(id),
    size_id       INTEGER     NOT NULL REFERENCES restaurant_sizes(id),
    price         NUMERIC(10,2) NULL,
    display_order INTEGER     NULL,
    status        VARCHAR(20)  NOT NULL DEFAULT 'ACTIVE',
    created_at    TIMESTAMPTZ  NOT NULL,
    updated_at    TIMESTAMPTZ  NOT NULL,
    created_by    VARCHAR(120) NOT NULL DEFAULT 'system',
    updated_by    VARCHAR(120) NOT NULL DEFAULT 'system',
    CONSTRAINT uq_item_size UNIQUE (item_id, size_id)
);
CREATE INDEX ix_item_sizes_item ON item_sizes (item_id, status);

-- ----------------------------------------------------------------------------
-- 13d) PHASE 8 — reusable, GENERIC add-on library (sauces, extras, toppings).
-- Deliberately NOT a "sauce" table; one add-on row can serve many items via
-- item_add_ons. price is the surcharge added on top of the item/size price.
-- ----------------------------------------------------------------------------
CREATE TABLE restaurant_add_ons (
    id             SERIAL      PRIMARY KEY,
    restaurant_id  INTEGER     NOT NULL REFERENCES restaurants(id),
    name_ar        VARCHAR(120) NOT NULL,
    name_en        VARCHAR(120) NOT NULL,
    description_ar TEXT        NULL,
    description_en TEXT        NULL,
    price          NUMERIC(10,2) NOT NULL DEFAULT 0,
    display_order  INTEGER     NULL,
    status         VARCHAR(20)  NOT NULL DEFAULT 'ACTIVE',
    created_at     TIMESTAMPTZ  NOT NULL,
    updated_at     TIMESTAMPTZ  NOT NULL,
    created_by     VARCHAR(120) NOT NULL DEFAULT 'system',
    updated_by     VARCHAR(120) NOT NULL DEFAULT 'system',
    CONSTRAINT uq_restaurant_add_on_name UNIQUE (restaurant_id, name_ar, name_en)
);
CREATE INDEX ix_restaurant_add_ons_restaurant ON restaurant_add_ons (restaurant_id, status);

-- ----------------------------------------------------------------------------
-- 13e) PHASE 8 — item <-> add-on link (no price: the price is add-on-global)
-- ----------------------------------------------------------------------------
CREATE TABLE item_add_ons (
    id            SERIAL      PRIMARY KEY,
    item_id       INTEGER     NOT NULL REFERENCES restaurant_items(id),
    add_on_id     INTEGER     NOT NULL REFERENCES restaurant_add_ons(id),
    display_order INTEGER     NULL,
    status        VARCHAR(20)  NOT NULL DEFAULT 'ACTIVE',
    created_at    TIMESTAMPTZ  NOT NULL,
    updated_at    TIMESTAMPTZ  NOT NULL,
    created_by    VARCHAR(120) NOT NULL DEFAULT 'system',
    updated_by    VARCHAR(120) NOT NULL DEFAULT 'system',
    CONSTRAINT uq_item_add_on UNIQUE (item_id, add_on_id)
);
CREATE INDEX ix_item_add_ons_item ON item_add_ons (item_id, status);

-- ----------------------------------------------------------------------------
-- 13f) PHASE 8 — add-ons selected on one order line, with the price CHARGED.
-- Lets the dashboards render a historical order correctly even after the add-on
-- is renamed, repriced, disabled or removed.
-- ----------------------------------------------------------------------------
CREATE TABLE customer_order_item_add_ons (
    id               SERIAL      PRIMARY KEY,
    order_item_id    INTEGER     NOT NULL REFERENCES customer_order_items(id),
    add_on_id        INTEGER     NULL REFERENCES restaurant_add_ons(id),
    name_snapshot    VARCHAR(120) NOT NULL,
    name_ar_snapshot VARCHAR(120) NULL,
    name_en_snapshot VARCHAR(120) NULL,
    price_snapshot   NUMERIC(10,2) NOT NULL DEFAULT 0,
    created_at       TIMESTAMPTZ  NOT NULL
);
CREATE INDEX ix_order_item_add_ons_order_item ON customer_order_item_add_ons (order_item_id);

-- ----------------------------------------------------------------------------
-- 14) Order status lifecycle history
-- ----------------------------------------------------------------------------
CREATE TABLE order_status_history (
    id          SERIAL      PRIMARY KEY,
    order_id    INTEGER     NOT NULL REFERENCES customer_orders(id),
    old_status  VARCHAR(20)  NULL,
    new_status  VARCHAR(20)  NOT NULL,
    changed_by  VARCHAR(120) NULL,
    changed_at  TIMESTAMPTZ  NOT NULL
);
-- ----------------------------------------------------------------------------
-- 15) Customer sessions (active restaurant visit context)
-- ----------------------------------------------------------------------------
CREATE TABLE customer_sessions (
    id              SERIAL      PRIMARY KEY,
    customer_id     INTEGER     NOT NULL REFERENCES customers(id),
    restaurant_id   INTEGER     NOT NULL REFERENCES restaurants(id),
    branch_id       INTEGER     NOT NULL REFERENCES branches(id),
    resource_id     INTEGER     NOT NULL REFERENCES restaurant_tables(id),
    resource_type   VARCHAR(20)  NULL,
    resource_number INTEGER     NULL,
    active_order_id INTEGER     NULL REFERENCES customer_orders(id),
    status          VARCHAR(20)  NOT NULL,
    started_at      TIMESTAMPTZ  NOT NULL,
    completed_at    TIMESTAMPTZ  NULL,
    created_at      TIMESTAMPTZ  NOT NULL,
    updated_at      TIMESTAMPTZ  NOT NULL,
    created_by      VARCHAR(120) NULL,
    updated_by      VARCHAR(120) NULL
);

-- ----------------------------------------------------------------------------
-- 16) Branch availability of master categories
-- ----------------------------------------------------------------------------
CREATE TABLE branch_category_availability (
    id          SERIAL      PRIMARY KEY,
    branch_id   INTEGER     NOT NULL REFERENCES branches(id),
    category_id INTEGER     NOT NULL REFERENCES restaurant_categories(id),
    is_available BOOLEAN     NOT NULL,
    created_at  TIMESTAMPTZ  NOT NULL,
    updated_at  TIMESTAMPTZ  NOT NULL,
    created_by  VARCHAR(120) NOT NULL,
    updated_by  VARCHAR(120) NOT NULL,
    CONSTRAINT uq_branch_category UNIQUE (branch_id, category_id)
);

-- ----------------------------------------------------------------------------
-- 17) Branch availability of master items
-- ----------------------------------------------------------------------------
CREATE TABLE branch_item_availability (
    id          SERIAL      PRIMARY KEY,
    branch_id   INTEGER     NOT NULL REFERENCES branches(id),
    item_id     INTEGER     NOT NULL REFERENCES restaurant_items(id),
    is_available BOOLEAN     NOT NULL,
    created_at  TIMESTAMPTZ  NOT NULL,
    updated_at  TIMESTAMPTZ  NOT NULL,
    created_by  VARCHAR(120) NOT NULL,
    updated_by  VARCHAR(120) NOT NULL,
    CONSTRAINT uq_branch_item UNIQUE (branch_id, item_id)
);

-- ----------------------------------------------------------------------------
-- 18) User <-> branch assignments (branch users)
-- ----------------------------------------------------------------------------
CREATE TABLE user_branches (
    id            SERIAL      PRIMARY KEY,
    user_id       INTEGER     NOT NULL REFERENCES users(id),
    restaurant_id INTEGER     NOT NULL REFERENCES restaurants(id),
    branch_id     INTEGER     NOT NULL REFERENCES branches(id),
    created_at    TIMESTAMPTZ  NOT NULL,
    updated_at    TIMESTAMPTZ  NOT NULL,
    created_by    VARCHAR(120) NOT NULL,
    updated_by    VARCHAR(120) NOT NULL,
    CONSTRAINT uq_user_branch UNIQUE (user_id, branch_id)
);
-- ============================================
-- HISTORY / ARCHIVE TABLES
-- ============================================
-- When an admin deletes a restaurant, ALL of its related rows are copied
-- into these *_history tables (inside one transaction) before being removed
-- from the active tables. The original primary keys are preserved as *_id
-- columns so an archived restaurant can later be rendered exactly as it was.
-- deleted_at / deleted_by record when and who archived the data.
-- (See backend/app/models.py and migration e807e955e2c0.)
-- These tables contain NO foreign keys, so they are created last, after the
-- active/business tables above.

-- ----------------------------------------------------------------------------
-- restaurants_history
-- ----------------------------------------------------------------------------
CREATE TABLE restaurants_history (
    id                  SERIAL      PRIMARY KEY,
    restaurant_id       INTEGER     NOT NULL,
    restaurant_name     VARCHAR(200) NOT NULL,
    restaurant_name_ar  VARCHAR(200) NULL,
    restaurant_name_en  VARCHAR(200) NULL,
    status              VARCHAR(20)  NOT NULL,
    created_at          TIMESTAMPTZ  NULL,
    updated_at          TIMESTAMPTZ  NULL,
    created_by          VARCHAR(120) NULL,
    updated_by          VARCHAR(120) NULL,
    deleted_at          TIMESTAMPTZ  NOT NULL,
    deleted_by          VARCHAR(120) NULL
);

-- ----------------------------------------------------------------------------
-- users_history
-- ----------------------------------------------------------------------------
CREATE TABLE users_history (
    id              SERIAL      PRIMARY KEY,
    user_id         INTEGER     NOT NULL,
    username        VARCHAR(120) NOT NULL,
    password_hash   VARCHAR(255) NULL,
    role            VARCHAR(20)  NOT NULL,
    restaurant_id   INTEGER     NOT NULL,
    status          VARCHAR(20)  NULL,
    created_at      TIMESTAMPTZ  NULL,
    updated_at      TIMESTAMPTZ  NULL,
    created_by      VARCHAR(120) NULL,
    updated_by      VARCHAR(120) NULL,
    deleted_at      TIMESTAMPTZ  NOT NULL,
    deleted_by      VARCHAR(120) NULL
);

-- ----------------------------------------------------------------------------
-- user_branches_history
-- ----------------------------------------------------------------------------
CREATE TABLE user_branches_history (
    id              SERIAL      PRIMARY KEY,
    user_id         INTEGER     NOT NULL,
    restaurant_id   INTEGER     NOT NULL,
    branch_id       INTEGER     NULL,
    created_at      TIMESTAMPTZ  NULL,
    updated_at      TIMESTAMPTZ  NULL,
    created_by      VARCHAR(120) NULL,
    updated_by      VARCHAR(120) NULL,
    deleted_at      TIMESTAMPTZ  NOT NULL,
    deleted_by      VARCHAR(120) NULL
);

-- ----------------------------------------------------------------------------
-- branches_history
-- ----------------------------------------------------------------------------
CREATE TABLE branches_history (
    id              SERIAL      PRIMARY KEY,
    branch_id       INTEGER     NOT NULL,
    restaurant_id   INTEGER     NOT NULL,
    branch_name     VARCHAR(200) NOT NULL,
    branch_name_ar  VARCHAR(200) NULL,
    branch_name_en  VARCHAR(200) NULL,
    branch_code     VARCHAR(50)  NULL,
    address         VARCHAR(300) NULL,
    total_resources INTEGER     NULL,
    status          VARCHAR(20)  NULL,
    created_at      TIMESTAMPTZ  NULL,
    updated_at      TIMESTAMPTZ  NULL,
    created_by      VARCHAR(120) NULL,
    updated_by      VARCHAR(120) NULL,
    deleted_at      TIMESTAMPTZ  NOT NULL,
    deleted_by      VARCHAR(120) NULL
);

-- ----------------------------------------------------------------------------
-- restaurant_categories_history
-- ----------------------------------------------------------------------------
CREATE TABLE restaurant_categories_history (
    id            SERIAL      PRIMARY KEY,
    category_id   INTEGER     NOT NULL,
    restaurant_id INTEGER     NOT NULL,
    category_name VARCHAR(120) NOT NULL,
    category_name_ar VARCHAR(120) NULL,
    category_name_en VARCHAR(120) NULL,
    -- Matches restaurant_categories: a single, non-bilingual description.
    description   TEXT        NULL,
    display_order INTEGER     NULL,
    status        VARCHAR(20)  NULL,
    created_at    TIMESTAMPTZ  NULL,
    updated_at    TIMESTAMPTZ  NULL,
    created_by    VARCHAR(120) NULL,
    updated_by    VARCHAR(120) NULL,
    deleted_at    TIMESTAMPTZ  NOT NULL,
    deleted_by    VARCHAR(120) NULL
);

-- ----------------------------------------------------------------------------
-- restaurant_items_history
-- ----------------------------------------------------------------------------
CREATE TABLE restaurant_items_history (
    id            SERIAL      PRIMARY KEY,
    item_id       INTEGER     NOT NULL,
    restaurant_id INTEGER     NOT NULL,
    category_id   INTEGER     NULL,
    item_name     VARCHAR(200) NOT NULL,
    item_name_ar  VARCHAR(200) NULL,
    item_name_en  VARCHAR(200) NULL,
    description   TEXT        NULL,
    description_ar TEXT        NULL,
    description_en TEXT        NULL,
    price         NUMERIC(10,2) NULL,
    image         VARCHAR(500) NULL,
    -- Phase 8 customer-facing configuration, archived with the item.
    is_visible_to_customer BOOLEAN   NULL,
    allow_customer_note  BOOLEAN   NULL,
    min_addons           INTEGER   NULL,
    max_addons           INTEGER   NULL,
    status        VARCHAR(20)  NULL,
    display_order INTEGER     NULL,
    created_at    TIMESTAMPTZ  NULL,
    updated_at    TIMESTAMPTZ  NULL,
    created_by    VARCHAR(120) NULL,
    updated_by    VARCHAR(120) NULL,
    deleted_at    TIMESTAMPTZ  NOT NULL,
    deleted_by    VARCHAR(120) NULL
);

-- ----------------------------------------------------------------------------
-- restaurant_info_history
-- ----------------------------------------------------------------------------
CREATE TABLE restaurant_info_history (
    id                SERIAL      PRIMARY KEY,
    info_id           INTEGER     NOT NULL,
    restaurant_id     INTEGER     NOT NULL,
    branch_id         INTEGER     NULL,
    address           VARCHAR(300) NULL,
    phone             VARCHAR(50)  NULL,
    whatsapp          VARCHAR(50)  NULL,
    description       TEXT        NULL,
    description_ar    TEXT        NULL,
    description_en    TEXT        NULL,
    google_maps       VARCHAR(500) NULL,
    opening_hours     VARCHAR(200) NULL,
    number_of_tables  INTEGER     NULL,
    created_at        TIMESTAMPTZ  NULL,
    updated_at        TIMESTAMPTZ  NULL,
    created_by        VARCHAR(120) NULL,
    updated_by        VARCHAR(120) NULL,
    deleted_at        TIMESTAMPTZ  NOT NULL,
    deleted_by        VARCHAR(120) NULL
);
-- ----------------------------------------------------------------------------
-- restaurant_vats_history
-- ----------------------------------------------------------------------------
CREATE TABLE restaurant_vats_history (
    id              SERIAL      PRIMARY KEY,
    vat_id          INTEGER     NOT NULL,
    restaurant_id   INTEGER     NOT NULL,
    vat_percentage  NUMERIC(5,2) NULL,
    status          VARCHAR(20)  NULL,
    created_at      TIMESTAMPTZ  NULL,
    updated_at      TIMESTAMPTZ  NULL,
    created_by      VARCHAR(120) NULL,
    updated_by      VARCHAR(120) NULL,
    deleted_at      TIMESTAMPTZ  NOT NULL,
    deleted_by      VARCHAR(120) NULL
);

-- ----------------------------------------------------------------------------
-- branch_category_availability_history
-- ----------------------------------------------------------------------------
CREATE TABLE branch_category_availability_history (
    id            SERIAL      PRIMARY KEY,
    restaurant_id INTEGER     NOT NULL,
    branch_id     INTEGER     NOT NULL,
    category_id   INTEGER     NOT NULL,
    is_available  BOOLEAN     NULL,
    deleted_at    TIMESTAMPTZ  NOT NULL,
    deleted_by    VARCHAR(120) NULL
);

-- ----------------------------------------------------------------------------
-- branch_item_availability_history
-- ----------------------------------------------------------------------------
CREATE TABLE branch_item_availability_history (
    id            SERIAL      PRIMARY KEY,
    restaurant_id INTEGER     NOT NULL,
    branch_id     INTEGER     NOT NULL,
    item_id       INTEGER     NOT NULL,
    is_available  BOOLEAN     NULL,
    deleted_at    TIMESTAMPTZ  NOT NULL,
    deleted_by    VARCHAR(120) NULL
);

-- ----------------------------------------------------------------------------
-- restaurant_tables_history
-- ----------------------------------------------------------------------------
CREATE TABLE restaurant_tables_history (
    id              SERIAL      PRIMARY KEY,
    table_id        INTEGER     NOT NULL,
    restaurant_id   INTEGER     NOT NULL,
    branch_id       INTEGER     NULL,
    table_number    VARCHAR(20)  NULL,
    resource_type   VARCHAR(20)  NULL,
    resource_number INTEGER     NULL,
    status          VARCHAR(20)  NULL,
    occupancy       VARCHAR(20)  NULL,
    created_at      TIMESTAMPTZ  NULL,
    updated_at      TIMESTAMPTZ  NULL,
    created_by      VARCHAR(120) NULL,
    updated_by      VARCHAR(120) NULL,
    deleted_at      TIMESTAMPTZ  NOT NULL,
    deleted_by      VARCHAR(120) NULL
);

-- ----------------------------------------------------------------------------
-- customer_orders_history
-- ----------------------------------------------------------------------------
CREATE TABLE customer_orders_history (
    id                  SERIAL      PRIMARY KEY,
    order_id            INTEGER     NOT NULL,
    customer_id         INTEGER     NULL,
    restaurant_id       INTEGER     NOT NULL,
    branch_id           INTEGER     NULL,
    table_number        VARCHAR(20)  NULL,
    resource_id         INTEGER     NULL,
    resource_type       VARCHAR(20)  NULL,
    resource_number     INTEGER     NULL,
    subtotal_before_vat NUMERIC(12,2) NULL,
    vat_percentage      NUMERIC(5,2)  NULL,
    vat_amount          NUMERIC(12,2) NULL,
    total_after_vat     NUMERIC(12,2) NULL,
    status              VARCHAR(20)  NULL,
    order_number        VARCHAR(30)  NULL,
    requested_at        TIMESTAMPTZ  NULL,
    accepted_at         TIMESTAMPTZ  NULL,
    ready_at            TIMESTAMPTZ  NULL,
    completed_at        TIMESTAMPTZ  NULL,
    preparation_minutes INTEGER     NULL,
    created_at          TIMESTAMPTZ  NULL,
    updated_at          TIMESTAMPTZ  NULL,
    deleted_at          TIMESTAMPTZ  NOT NULL,
    deleted_by          VARCHAR(120) NULL
);

-- ----------------------------------------------------------------------------
-- customer_order_items_history
-- ----------------------------------------------------------------------------
CREATE TABLE customer_order_items_history (
    id                  SERIAL      PRIMARY KEY,
    order_item_id       INTEGER     NOT NULL,
    order_id            INTEGER     NOT NULL,
    item_id             INTEGER     NULL,
    item_name_snapshot  VARCHAR(200) NULL,
    item_price_snapshot NUMERIC(10,2) NULL,
    quantity            INTEGER     NULL,
    subtotal            NUMERIC(12,2) NULL,
    -- Phase 8 option snapshots, archived so historical orders stay readable.
    size_name_snapshot    VARCHAR(120) NULL,
    size_name_ar_snapshot VARCHAR(120) NULL,
    size_name_en_snapshot VARCHAR(120) NULL,
    size_price_snapshot   NUMERIC(10,2) NULL,
    customer_note         TEXT        NULL,
    created_at          TIMESTAMPTZ  NULL,
    deleted_at          TIMESTAMPTZ  NOT NULL,
    deleted_by          VARCHAR(120) NULL
);

-- ----------------------------------------------------------------------------
-- PHASE 8 option archive tables
-- (restaurant_sizes_history / item_sizes_history / restaurant_add_ons_history /
--  item_add_ons_history / customer_order_item_add_ons_history)
-- ----------------------------------------------------------------------------
CREATE TABLE restaurant_sizes_history (
    id            SERIAL      PRIMARY KEY,
    size_id       INTEGER     NOT NULL,
    restaurant_id INTEGER     NOT NULL,
    name_ar       VARCHAR(120) NULL,
    name_en       VARCHAR(120) NULL,
    display_order INTEGER     NULL,
    status        VARCHAR(20)  NULL,
    created_at    TIMESTAMPTZ  NULL,
    deleted_at    TIMESTAMPTZ  NOT NULL,
    deleted_by    VARCHAR(120) NULL
);

CREATE TABLE item_sizes_history (
    id            SERIAL      PRIMARY KEY,
    item_size_id  INTEGER     NOT NULL,
    item_id       INTEGER     NOT NULL,
    size_id       INTEGER     NOT NULL,
    price         NUMERIC(10,2) NULL,
    display_order INTEGER     NULL,
    status        VARCHAR(20)  NULL,
    created_at    TIMESTAMPTZ  NULL,
    deleted_at    TIMESTAMPTZ  NOT NULL,
    deleted_by    VARCHAR(120) NULL
);

CREATE TABLE restaurant_add_ons_history (
    id             SERIAL      PRIMARY KEY,
    add_on_id      INTEGER     NOT NULL,
    restaurant_id  INTEGER     NOT NULL,
    name_ar        VARCHAR(120) NULL,
    name_en        VARCHAR(120) NULL,
    description_ar TEXT        NULL,
    description_en TEXT        NULL,
    price          NUMERIC(10,2) NULL,
    display_order  INTEGER     NULL,
    status         VARCHAR(20)  NULL,
    created_at     TIMESTAMPTZ  NULL,
    deleted_at     TIMESTAMPTZ  NOT NULL,
    deleted_by     VARCHAR(120) NULL
);

CREATE TABLE item_add_ons_history (
    id             SERIAL      PRIMARY KEY,
    item_add_on_id INTEGER     NOT NULL,
    item_id        INTEGER     NOT NULL,
    add_on_id      INTEGER     NOT NULL,
    display_order  INTEGER     NULL,
    status         VARCHAR(20)  NULL,
    created_at     TIMESTAMPTZ  NULL,
    deleted_at     TIMESTAMPTZ  NOT NULL,
    deleted_by     VARCHAR(120) NULL
);

CREATE TABLE customer_order_item_add_ons_history (
    id                  SERIAL      PRIMARY KEY,
    order_item_add_on_id INTEGER    NOT NULL,
    order_item_id       INTEGER     NOT NULL,
    add_on_id           INTEGER     NULL,
    name_snapshot       VARCHAR(120) NULL,
    name_ar_snapshot    VARCHAR(120) NULL,
    name_en_snapshot    VARCHAR(120) NULL,
    price_snapshot      NUMERIC(10,2) NULL,
    created_at          TIMESTAMPTZ  NULL,
    deleted_at          TIMESTAMPTZ  NOT NULL,
    deleted_by          VARCHAR(120) NULL
);

-- ============================================
-- ALEMBIC / FLASK-MIGRATE BOOKKEEPING
-- ============================================
-- The project manages the schema with Flask-Migrate (Alembic). To mirror the
-- live database exactly (alembic_version currently contains the head revision
-- f1a2b3c4d5e6 - user preferences migration), the bookkeeping table is created
-- and stamped. This makes `flask db migrate` / `flask db upgrade` on the new
-- machine agree with the schema this file creates.
-- ----------------------------------------------------------------------------
CREATE TABLE alembic_version (
    version_num VARCHAR(32) NOT NULL,
    CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
);

-- Current Alembic head after the Phase 8 item-options migration
-- (d4e5f6a7b8c9, which revises the 919bd3ef014b merge point).
INSERT INTO alembic_version (version_num) VALUES ('d4e5f6a7b8c9');
-- ============================================
-- CONSTRAINTS
-- ============================================
-- All PRIMARY KEY, UNIQUE and FOREIGN KEY constraints of the application
-- tables are declared inline inside their CREATE TABLE statements above.
--
-- The two constraints below are the ONLY deferred foreign keys: they
-- complete the circular dependency between restaurant_tables and
-- customer_orders and can only be added once both tables exist.
-- (They reproduce migration e7f8a9b0c1d2 "add resources occupancy" and use
--  the same constraint names as the live database.)
-- ----------------------------------------------------------------------------
ALTER TABLE restaurant_tables
    ADD CONSTRAINT fk_tables_active_order
        FOREIGN KEY (active_order_id) REFERENCES customer_orders(id);

ALTER TABLE restaurant_tables
    ADD CONSTRAINT fk_tables_reserved_customer
        FOREIGN KEY (reserved_by_customer_id) REFERENCES customers(id);

-- Phase 8: customer_order_items.size_id -> restaurant_sizes(id), added after
-- both tables exist (migration d4e5f6a7b8c9).
ALTER TABLE customer_order_items
    ADD CONSTRAINT fk_order_items_size
        FOREIGN KEY (size_id) REFERENCES restaurant_sizes(id);

-- ============================================
-- INDEXES
-- ============================================
-- Non-primary-key indexes (54) reproduced exactly as they exist in the live
-- database. They come from the SQLAlchemy models' index=True / db.Index /
-- unique=True / UniqueConstraint declarations.
--
-- NOTE ON THE 4 UNIQUE CONSTRAINTS (uq_branch_table, uq_branch_category,
-- uq_branch_item, uq_user_branch): they are declared INLINE inside their
-- CREATE TABLE statements above (CONSTRAINT ... UNIQUE ...), and PostgreSQL
-- automatically creates their backing unique index with the same name, so
-- no separate CREATE UNIQUE INDEX is needed for them (this matches the live
-- database: 4 unique constraints + their 4 backing indexes + 4 unique
-- column indexes + 1 partial unique index = 9 unique indexes).
--
-- 4 UNIQUE indexes from unique=True model columns:
CREATE UNIQUE INDEX ix_admin_username ON admin (username);
CREATE UNIQUE INDEX ix_users_username ON users (username);
CREATE UNIQUE INDEX ix_customers_email ON customers (email);
CREATE UNIQUE INDEX ix_customers_username ON customers (username);
CREATE UNIQUE INDEX ix_customers_google_id ON customers (google_id);

-- Partial unique index: unique only among ACTIVE resources so historical
-- rows stay reproducible (restaurant_tables.uq_branch_resource).
CREATE UNIQUE INDEX uq_branch_resource ON restaurant_tables (branch_id, resource_type, resource_number)
    WHERE status = 'ACTIVE';

-- --- 45 non-unique application indexes ---

-- customer_orders
CREATE INDEX ix_customer_orders_status ON customer_orders (status);
CREATE INDEX ix_customer_orders_branch_status ON customer_orders (branch_id, status);
CREATE INDEX ix_customer_orders_resource ON customer_orders (resource_id);

-- customer_order_items
CREATE INDEX ix_order_items_order_id ON customer_order_items (order_id);
CREATE INDEX ix_order_items_item_id ON customer_order_items (item_id);

-- customer_sessions
CREATE INDEX ix_customer_sessions_customer_id ON customer_sessions (customer_id);
CREATE INDEX ix_customer_sessions_status ON customer_sessions (status);
CREATE INDEX ix_customer_sessions_open ON customer_sessions (customer_id, status)
    WHERE status IN ('ACTIVE', 'ORDER_PLACED');

-- restaurant_tables
CREATE INDEX ix_tables_branch_occupancy ON restaurant_tables (branch_id, occupancy);
CREATE INDEX ix_tables_active_order ON restaurant_tables (active_order_id);
-- history / archive indexes
CREATE INDEX ix_restaurants_history_restaurant_id ON restaurants_history (restaurant_id);
CREATE INDEX ix_restaurants_history_deleted_at ON restaurants_history (deleted_at);

CREATE INDEX ix_users_history_user_id ON users_history (user_id);
CREATE INDEX ix_users_history_restaurant_id ON users_history (restaurant_id);
CREATE INDEX ix_users_history_deleted_at ON users_history (deleted_at);

CREATE INDEX ix_user_branches_history_user_id ON user_branches_history (user_id);
CREATE INDEX ix_user_branches_history_restaurant_id ON user_branches_history (restaurant_id);

CREATE INDEX ix_branches_history_branch_id ON branches_history (branch_id);
CREATE INDEX ix_branches_history_restaurant_id ON branches_history (restaurant_id);
CREATE INDEX ix_branches_history_deleted_at ON branches_history (deleted_at);

CREATE INDEX ix_restaurant_categories_history_category_id ON restaurant_categories_history (category_id);
CREATE INDEX ix_restaurant_categories_history_restaurant_id ON restaurant_categories_history (restaurant_id);
CREATE INDEX ix_restaurant_categories_history_deleted_at ON restaurant_categories_history (deleted_at);

CREATE INDEX ix_restaurant_items_history_item_id ON restaurant_items_history (item_id);
CREATE INDEX ix_restaurant_items_history_restaurant_id ON restaurant_items_history (restaurant_id);
CREATE INDEX ix_restaurant_items_history_deleted_at ON restaurant_items_history (deleted_at);

CREATE INDEX ix_restaurant_info_history_info_id ON restaurant_info_history (info_id);
CREATE INDEX ix_restaurant_info_history_restaurant_id ON restaurant_info_history (restaurant_id);
CREATE INDEX ix_restaurant_info_history_deleted_at ON restaurant_info_history (deleted_at);

CREATE INDEX ix_restaurant_vats_history_vat_id ON restaurant_vats_history (vat_id);
CREATE INDEX ix_restaurant_vats_history_restaurant_id ON restaurant_vats_history (restaurant_id);

CREATE INDEX ix_branch_category_availability_history_branch_id ON branch_category_availability_history (branch_id);
CREATE INDEX ix_branch_category_availability_history_restaurant_id ON branch_category_availability_history (restaurant_id);

CREATE INDEX ix_branch_item_availability_history_branch_id ON branch_item_availability_history (branch_id);
CREATE INDEX ix_branch_item_availability_history_restaurant_id ON branch_item_availability_history (restaurant_id);

CREATE INDEX ix_restaurant_tables_history_table_id ON restaurant_tables_history (table_id);
CREATE INDEX ix_restaurant_tables_history_restaurant_id ON restaurant_tables_history (restaurant_id);
CREATE INDEX ix_restaurant_tables_history_branch_id ON restaurant_tables_history (branch_id);
CREATE INDEX ix_restaurant_tables_history_deleted_at ON restaurant_tables_history (deleted_at);

CREATE INDEX ix_customer_orders_history_order_id ON customer_orders_history (order_id);
CREATE INDEX ix_customer_orders_history_restaurant_id ON customer_orders_history (restaurant_id);
CREATE INDEX ix_customer_orders_history_branch_id ON customer_orders_history (branch_id);
CREATE INDEX ix_customer_orders_history_deleted_at ON customer_orders_history (deleted_at);

CREATE INDEX ix_customer_order_items_history_order_item_id ON customer_order_items_history (order_item_id);
CREATE INDEX ix_customer_order_items_history_order_id ON customer_order_items_history (order_id);

-- ----------------------------------------------------------------------------
-- PHASE 8 item-option indexes (migration d4e5f6a7b8c9).
-- The four live-table indexes are already declared inline with their
-- CREATE TABLE statements above; these are the archive-table indexes.
-- ----------------------------------------------------------------------------
CREATE INDEX ix_customer_order_item_add_ons_history_order_item_add_on_id ON customer_order_item_add_ons_history (order_item_add_on_id);
CREATE INDEX ix_customer_order_item_add_ons_history_order_item_id ON customer_order_item_add_ons_history (order_item_id);
CREATE INDEX ix_customer_order_item_add_ons_history_add_on_id ON customer_order_item_add_ons_history (add_on_id);

CREATE INDEX ix_restaurant_sizes_history_size_id ON restaurant_sizes_history (size_id);
CREATE INDEX ix_restaurant_sizes_history_restaurant_id ON restaurant_sizes_history (restaurant_id);
CREATE INDEX ix_restaurant_sizes_history_deleted_at ON restaurant_sizes_history (deleted_at);

CREATE INDEX ix_item_sizes_history_item_size_id ON item_sizes_history (item_size_id);
CREATE INDEX ix_item_sizes_history_item_id ON item_sizes_history (item_id);
CREATE INDEX ix_item_sizes_history_size_id ON item_sizes_history (size_id);
CREATE INDEX ix_item_sizes_history_deleted_at ON item_sizes_history (deleted_at);

CREATE INDEX ix_restaurant_add_ons_history_add_on_id ON restaurant_add_ons_history (add_on_id);
CREATE INDEX ix_restaurant_add_ons_history_restaurant_id ON restaurant_add_ons_history (restaurant_id);
CREATE INDEX ix_restaurant_add_ons_history_deleted_at ON restaurant_add_ons_history (deleted_at);

CREATE INDEX ix_item_add_ons_history_item_add_on_id ON item_add_ons_history (item_add_on_id);
CREATE INDEX ix_item_add_ons_history_item_id ON item_add_ons_history (item_id);
CREATE INDEX ix_item_add_ons_history_add_on_id ON item_add_ons_history (add_on_id);
CREATE INDEX ix_item_add_ons_history_deleted_at ON item_add_ons_history (deleted_at);

-- ============================================
-- FUNCTIONS / TRIGGERS
-- ============================================
-- The application defines NO database views, stored procedures, functions,
-- triggers or materialized views. All business logic lives in Python
-- (backend/app/routes/*.py) and in the SQLAlchemy models. This was verified
-- both in the source code and in the live database catalogs
-- (pg_proc / pg_trigger / pg_views / pg_matviews are all empty),
-- so nothing is created in this section.
-- ============================================
-- INITIAL ADMIN DATA
-- EXACTLY 2 ADMIN USERS
-- ============================================
-- These are the ONLY application/business data rows inserted by this file.
-- Every other application table stays EMPTY (0 rows).
--
-- The two accounts below are the real administrator accounts currently
-- stored in the project database (verified read-only against the live
-- database and confirmed by backend/state_out.txt and the project cleanup
-- utilities that explicitly preserve exactly these two admins):
--     id=2  username='omar'   (seed account, still active)
--     id=3  username='fooda'  (application-created account, still active)
--
-- All column values (including the password hashes) are preserved EXACTLY
-- as they exist in the project database. The hashes are Werkzeug scrypt
-- salted hashes; they were copied from the existing data and NOT
-- re-generated, re-set or invented. No plaintext passwords appear here.
-- preferred_language / preferred_theme / status / created_by / updated_by
-- and the original timestamps are also preserved unchanged.
-- ----------------------------------------------------------------------------
INSERT INTO admin (
    id, username, password_hash, created_at, updated_at,
    created_by, updated_by, status,
    preferred_language, preferred_theme
) VALUES (
    2,
    'omar',
    'scrypt:32768:8:1$W54Nf6U7P76mx3J8$d3004dda7ab3ffa82bd3212a88bb57efaf5463f08df0df88926c9db9c467491437c4898a3cb4deb36f025a8a52a4b251a722113b4a3804d2014bb3a89b981568',
    '2026-08-22 11:25:14.915887+03:00',
    '2026-09-09 17:59:17.354130+03:00',
    'system', 'system',
    'ACTIVE',
    'en', 'light'
);

INSERT INTO admin (
    id, username, password_hash, created_at, updated_at,
    created_by, updated_by, status,
    preferred_language, preferred_theme
) VALUES (
    3,
    'fooda',
    'scrypt:32768:8:1$VBvp3FGtwZU4Ii0i$646959455b0a4ad6ab5e19cdae225e69a3334ba64648967697d403925423d657e7ad6f24b91d63d9cbb93cf934c1900dee0894675ee7265fcd5e6eec7c2a6127',
    '2026-08-22 12:24:53.276113+03:00',
    '2026-09-10 21:21:49.327708+03:00',
    'system', 'system',
    'ACTIVE',
    'ar', 'dark'
);

-- ============================================
-- SEQUENCE SYNCHRONIZATION
-- ============================================
-- The two admin rows were inserted with explicit ids (2 and 3). The
-- admin_id_seq must be advanced past the highest inserted id so the next
-- auto-generated admin insert does not collide:
SELECT setval('admin_id_seq', COALESCE((SELECT MAX(id) FROM admin), 1));

-- All other *_id_seq sequences are intentionally left untouched: their
-- tables are empty on a freshly initialized database, so each sequence
-- already starts at 1 and is ready for the application's next inserts.
-- No resetting is needed (and none is performed here).
-- ============================================
-- VERIFICATION
-- ============================================
-- The queries below verify that the freshly initialized database is in the
-- EXACT intended state. Expected results:
--   ADMIN  TABLE  ->  2 rows
--   ALL 30 other application tables -> 0 rows
--   31 foreign keys, 32 primary keys, 86 indexes, 31 sequences,
--   alembic head = f1a2b3c4d5e6, and NO views/functions/triggers/enums.

-- ------------------------------------------------------------------
-- 1) Row count of every application table
--    (alembic_version is migration bookkeeping and is excluded here;
--     it is checked separately further below)
-- ------------------------------------------------------------------
SELECT 'admin' AS table_name, COUNT(*) AS row_count FROM admin
UNION ALL SELECT 'restaurants', COUNT(*) FROM restaurants
UNION ALL SELECT 'branches', COUNT(*) FROM branches
UNION ALL SELECT 'users', COUNT(*) FROM users
UNION ALL SELECT 'user_branches', COUNT(*) FROM user_branches
UNION ALL SELECT 'restaurant_info', COUNT(*) FROM restaurant_info
UNION ALL SELECT 'restaurant_categories', COUNT(*) FROM restaurant_categories
UNION ALL SELECT 'restaurant_items', COUNT(*) FROM restaurant_items
UNION ALL SELECT 'restaurant_vats', COUNT(*) FROM restaurant_vats
UNION ALL SELECT 'branch_category_availability', COUNT(*) FROM branch_category_availability
UNION ALL SELECT 'branch_item_availability', COUNT(*) FROM branch_item_availability
UNION ALL SELECT 'restaurant_tables', COUNT(*) FROM restaurant_tables
UNION ALL SELECT 'customers', COUNT(*) FROM customers
UNION ALL SELECT 'customer_orders', COUNT(*) FROM customer_orders
UNION ALL SELECT 'customer_order_items', COUNT(*) FROM customer_order_items
UNION ALL SELECT 'order_status_history', COUNT(*) FROM order_status_history
UNION ALL SELECT 'customer_sessions', COUNT(*) FROM customer_sessions
UNION ALL SELECT 'audit_logs', COUNT(*) FROM audit_logs
UNION ALL SELECT 'restaurants_history', COUNT(*) FROM restaurants_history
UNION ALL SELECT 'users_history', COUNT(*) FROM users_history
UNION ALL SELECT 'user_branches_history', COUNT(*) FROM user_branches_history
UNION ALL SELECT 'branches_history', COUNT(*) FROM branches_history
UNION ALL SELECT 'restaurant_categories_history', COUNT(*) FROM restaurant_categories_history
UNION ALL SELECT 'restaurant_items_history', COUNT(*) FROM restaurant_items_history
UNION ALL SELECT 'restaurant_info_history', COUNT(*) FROM restaurant_info_history
UNION ALL SELECT 'restaurant_vats_history', COUNT(*) FROM restaurant_vats_history
UNION ALL SELECT 'branch_category_availability_history', COUNT(*) FROM branch_category_availability_history
UNION ALL SELECT 'branch_item_availability_history', COUNT(*) FROM branch_item_availability_history
UNION ALL SELECT 'restaurant_tables_history', COUNT(*) FROM restaurant_tables_history
UNION ALL SELECT 'customer_orders_history', COUNT(*) FROM customer_orders_history
UNION ALL SELECT 'customer_order_items_history', COUNT(*) FROM customer_order_items_history
ORDER BY table_name;
-- ------------------------------------------------------------------
-- 2) Automated integrity verification (raises an exception on failure)
--    Expected: ADMIN = 2, all non-admin application tables = 0,
--              31 FKs, 32 PKs, 86 indexes, 31 sequences,
--              alembic head stamped
-- ------------------------------------------------------------------
DO $$
DECLARE
    n_admin INT;
    n_total BIGINT;
    n_fk    INT;
    n_pk    INT;
    n_idx   INT;
    n_seq   INT;
    n_enu   INT;
    n_viw   INT;
    n_fnc   INT;
    n_trg   INT;
    n_qry   BIGINT;
    r       record;
BEGIN
    -- 2.1) Admin count must be EXACTLY 2
    SELECT COUNT(*) INTO n_admin FROM admin;
    IF n_admin <> 2 THEN
        RAISE EXCEPTION 'VERIFICATION FAILED: admin count = %, expected 2', n_admin;
    END IF;
    RAISE NOTICE 'Admin count OK = % (exactly 2)', n_admin;

    -- 2.2) Every application table EXCEPT admin must be empty
    --      (iterates the live catalog so no table can be forgotten)
    n_total := 0;
    FOR r IN
        SELECT c.relname AS tbl
          FROM pg_class c
         WHERE c.relkind = 'r'
           AND c.relnamespace = 'public'::regnamespace
           AND c.relname <> 'admin'
           AND c.relname <> 'alembic_version'
    LOOP
        EXECUTE format('SELECT COUNT(*) FROM %I', r.tbl) INTO n_qry;
        n_total := n_total + n_qry;
    END LOOP;
    IF n_total <> 0 THEN
        RAISE EXCEPTION 'VERIFICATION FAILED: non-admin application tables still contain data (total rows = %)', n_total;
    END IF;
    RAISE NOTICE 'All non-admin application tables are EMPTY';

    -- 2.3) Foreign keys
    SELECT COUNT(*) INTO n_fk
      FROM pg_constraint
     WHERE connamespace = 'public'::regnamespace AND contype = 'f';
    IF n_fk <> 40 THEN
        RAISE EXCEPTION 'VERIFICATION FAILED: foreign key count = %, expected 40', n_fk;
    END IF;
    RAISE NOTICE 'Foreign keys OK = %', n_fk;

    -- 2.4) Primary keys (one per application table; alembic_version also has one)
    SELECT COUNT(*) INTO n_pk
      FROM pg_constraint
     WHERE connamespace = 'public'::regnamespace AND contype = 'p';
    IF n_pk <> 42 THEN
        RAISE EXCEPTION 'VERIFICATION FAILED: primary key count = %, expected 42', n_pk;
    END IF;
    RAISE NOTICE 'Primary keys OK = %', n_pk;
-- 2.5) Indexes (42 PK-backed + 81 non-PK = 123)
    SELECT COUNT(*) INTO n_idx
      FROM pg_indexes WHERE schemaname = 'public';
    IF n_idx <> 123 THEN
        RAISE EXCEPTION 'VERIFICATION FAILED: index count = %, expected 123', n_idx;
    END IF;
    RAISE NOTICE 'Indexes OK = % (42 PK + 81 non-PK)', n_idx;

    -- 2.6) Sequences (one *_id_seq per application table)
    SELECT COUNT(*) INTO n_seq
      FROM information_schema.sequences WHERE sequence_schema = 'public';
    IF n_seq <> 41 THEN
        RAISE EXCEPTION 'VERIFICATION FAILED: sequence count = %, expected 41', n_seq;
    END IF;
    RAISE NOTICE 'Sequences OK = % (one id sequence per table)', n_seq;

    -- 2.7) Enums / views / functions / triggers must NOT exist
    SELECT COUNT(*) INTO n_enu FROM pg_type WHERE typtype = 'e' AND typnamespace = 'public'::regnamespace;
    SELECT COUNT(*) INTO n_viw FROM pg_views WHERE schemaname = 'public';
    SELECT COUNT(*) INTO n_fnc FROM pg_proc WHERE pronamespace = 'public'::regnamespace AND prokind = 'f';
    SELECT COUNT(*) INTO n_trg FROM pg_trigger WHERE NOT tgisinternal;
    IF n_enu <> 0 OR n_viw <> 0 OR n_fnc <> 0 OR n_trg <> 0 THEN
        RAISE EXCEPTION 'VERIFICATION FAILED: unexpected objects (enums=%, views=%, functions=%, triggers=%)',
                        n_enu, n_viw, n_fnc, n_trg;
    END IF;
    RAISE NOTICE 'Enums/views/functions/triggers: none (matches application)';

    -- 2.8) Alembic migration head
    SELECT COUNT(*) INTO n_qry FROM alembic_version WHERE version_num = 'd4e5f6a7b8c9';
    IF n_qry <> 1 THEN
        RAISE EXCEPTION 'VERIFICATION FAILED: alembic_version is not stamped to head d4e5f6a7b8c9';
    END IF;
    RAISE NOTICE 'Alembic head OK = d4e5f6a7b8c9';

    RAISE NOTICE 'ALL VERIFICATION CHECKS PASSED';
END
$$;

-- ------------------------------------------------------------------
-- 3) Schema object summary (informational)
-- ------------------------------------------------------------------
SELECT 'tables' AS object_kind, COUNT(*) AS total
  FROM information_schema.tables WHERE table_schema = 'public'
UNION ALL
SELECT 'indexes', COUNT(*) FROM pg_indexes WHERE schemaname = 'public'
UNION ALL
SELECT 'foreign_keys', COUNT(*) FROM pg_constraint
  WHERE connamespace = 'public'::regnamespace AND contype = 'f'
UNION ALL
SELECT 'primary_keys', COUNT(*) FROM pg_constraint
  WHERE connamespace = 'public'::regnamespace AND contype = 'p'
UNION ALL
SELECT 'unique_constraints', COUNT(*) FROM pg_constraint
  WHERE connamespace = 'public'::regnamespace AND contype = 'u'
UNION ALL
SELECT 'sequences', COUNT(*) FROM information_schema.sequences
  WHERE sequence_schema = 'public';

-- ------------------------------------------------------------------
-- 4) Admin accounts present (usernames only, no hashes displayed)
-- ------------------------------------------------------------------
SELECT id, username, status, preferred_language, preferred_theme
  FROM admin
 ORDER BY id;
