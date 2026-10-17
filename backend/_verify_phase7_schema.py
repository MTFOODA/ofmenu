import psycopg2

conn = psycopg2.connect('postgresql://postgres:CHANGE-ME@localhost:5432/restaurant_menu_db')
cur = conn.cursor()
cur.execute('SELECT version_num FROM alembic_version')
print('head:', cur.fetchone())
for t in ('restaurants', 'branches', 'restaurant_categories', 'restaurant_items', 'restaurant_info',
          'restaurants_history', 'branches_history', 'restaurant_categories_history',
          'restaurant_items_history', 'restaurant_info_history'):
    cur.execute(
        "SELECT column_name FROM information_schema.columns "
        "WHERE table_name=%s AND (column_name LIKE '%%_ar' OR column_name LIKE '%%_en') "
        "ORDER BY column_name", (t,))
    print(t, '->', [r[0] for r in cur.fetchall()])
cur.execute('SELECT id, restaurant_name, restaurant_name_ar, restaurant_name_en FROM restaurants')
print(cur.fetchall())
cur.execute('SELECT id, item_name, item_name_ar, item_name_en, description_ar, description_en FROM restaurant_items LIMIT 2')
print(cur.fetchall())
conn.close()
print('OK')
