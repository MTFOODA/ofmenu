-- For disposable local PostgreSQL only. Never run against a hosted project.
begin;
create role anon;
create role service_role;
create role authenticated;
create schema auth;
create schema storage;
create table auth.sessions(id uuid primary key,user_id uuid);
create function auth.jwt() returns jsonb language sql as $$ select jsonb_build_object('session_id',current_setting('request.jwt.claim.sub',true)::uuid) $$;
create table auth.users(id uuid primary key,email text,encrypted_password text,raw_user_meta_data jsonb,email_confirmed_at timestamptz default now());
create function auth.uid() returns uuid language sql as $$ select current_setting('request.jwt.claim.sub',true)::uuid $$;
create table storage.buckets(id text,name text,public boolean,file_size_limit int,allowed_mime_types text[]);
create table storage.objects(name text,bucket_id text);
\ir ../migrations/20270101150655_ofmenu.sql
\ir ../migrations/20270101152214_account_setup.sql
\ir ../migrations/20270101153321_first_login.sql
\ir ../migrations/20270101161038_branch_access_and_reporting.sql
\ir ../migrations/20270101173026_order_tracking_and_branch_dashboards.sql
\ir ../migrations/20270101181649_menu_options_and_manager_dashboard.sql
\ir flow.sql
rollback;
