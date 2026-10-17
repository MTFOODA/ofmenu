"""Validate database_full_migration.sql against the live schema.

Creates a throwaway database, applies database_full_migration.sql to it, then
compares the resulting table/column set with the LIVE database and reports any
difference. The live database is never modified; the scratch DB is dropped.
"""
import os
import subprocess
import sys

import psycopg2

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SQL = os.path.join(ROOT, 'database_full_migration.sql')
ADMIN_DSN = 'postgresql://postgres:CHANGE-ME@localhost:5432/postgres'
LIVE_DSN = 'postgresql://postgres:CHANGE-ME@localhost:5432/restaurant_menu_db'
SCRATCH = 'menu_full_migration_check'

SCHEMA_SQL = """
select table_name || '.' || column_name
from information_schema.columns
where table_schema = 'public'
"""


def schema_of(dsn):
    with psycopg2.connect(dsn) as conn, conn.cursor() as cur:
        cur.execute(SCHEMA_SQL)
        return {r[0] for r in cur.fetchall()}


def _admin_exec(sql):
    """Run a statement that cannot live in a transaction (CREATE/DROP DATABASE)."""
    conn = psycopg2.connect(ADMIN_DSN)
    try:
        conn.autocommit = True
        with conn.cursor() as cur:
            cur.execute(sql)
    finally:
        conn.close()


def drop_scratch():
    _admin_exec('DROP DATABASE IF EXISTS %s WITH (FORCE)' % SCRATCH)


def main():
    drop_scratch()
    _admin_exec('CREATE DATABASE %s' % SCRATCH)
    print(f'created scratch database: {SCRATCH}')

    scratch_dsn = ADMIN_DSN.rsplit('/', 1)[0] + '/' + SCRATCH
    # Run the file through the real psql client. psycopg2 would wrap a
    # multi-statement execute() in ONE implicit transaction, so the file's own
    # verification block would roll the whole schema back on any assertion.
    psql = r'C:\Program Files\PostgreSQL\18\bin\psql.exe'
    if not os.path.isfile(psql):
        raise SystemExit(f'psql not found at {psql}')
    result = subprocess.run(
        [psql, '-v', 'ON_ERROR_STOP=0', '-q', '-f', SQL,
         ADMIN_DSN.rsplit('/', 1)[0] + '/' + SCRATCH],
        capture_output=True, text=True)
    if 'ERROR' in result.stdout + result.stderr:
        print('database_full_migration.sql reported errors:')
        for line in (result.stdout + result.stderr).splitlines():
            if 'ERROR' in line or 'NOTICE' in line:
                print(' ', line)
    else:
        print('database_full_migration.sql applied WITHOUT errors')
    if 'ALL VERIFICATION CHECKS PASSED' not in (result.stdout + result.stderr):
        print('WARNING: the file\'s self-verification did not report success.')

    scratch = schema_of(scratch_dsn)
    live = schema_of(LIVE_DSN)

    only_live = sorted(live - scratch)
    only_scratch = sorted(scratch - live)

    print(f'\nlive columns   : {len(live)}')
    print(f'scratch columns: {len(scratch)}')

    ok = True
    if only_live:
        ok = False
        print(f'\nMISSING from database_full_migration.sql ({len(only_live)}):')
        for c in only_live:
            print('  -', c)
    if only_scratch:
        ok = False
        print(f'\nEXTRA in database_full_migration.sql ({len(only_scratch)}):')
        for c in only_scratch:
            print('  +', c)

    # ---- index-level diff (catches a missing CREATE INDEX that the SQL's own
    #      count assertion would otherwise only report as a number) ----
    IDX_SQL = "select indexname from pg_indexes where schemaname = 'public'"

    def indexes_of(dsn):
        with psycopg2.connect(dsn) as conn, conn.cursor() as cur:
            cur.execute(IDX_SQL)
            return {r[0] for r in cur.fetchall()}

    li, si = indexes_of(LIVE_DSN), indexes_of(scratch_dsn)
    miss_idx = sorted(li - si)
    extra_idx = sorted(si - li)
    print(f'\nlive indexes   : {len(li)}')
    print(f'scratch indexes: {len(si)}')
    if miss_idx:
        ok = False
        print(f'\nMISSING indexes ({len(miss_idx)}):')
        for i in miss_idx:
            print('  -', i)
    if extra_idx:
        ok = False
        print(f'\nEXTRA indexes ({len(extra_idx)}):')
        for i in extra_idx:
            print('  +', i)

    if ok:
        print('\nRESULT: the full migration file matches the live schema exactly.')

    drop_scratch()
    print('scratch database dropped')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
