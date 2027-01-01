-- For disposable local PostgreSQL only. Never run against a hosted project.
begin;
create role anon;
create role service_role;
create role authenticated;
create schema auth;
create schema storage;
create table auth.users(id uuid primary key,email text,encrypted_password text,raw_user_meta_data jsonb,email_confirmed_at timestamptz default now());
create function auth.uid() returns uuid language sql as $$ select current_setting('request.jwt.claim.sub',true)::uuid $$;
create table storage.buckets(id text,name text,public boolean,file_size_limit int,allowed_mime_types text[]);
create table storage.objects(name text,bucket_id text);
\ir ../migrations/20270101150655_ofmenu.sql
\ir ../migrations/20270101152214_account_setup.sql
\ir ../migrations/20270101153321_first_login.sql
\ir flow.sql
rollback;
