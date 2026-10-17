"""Phase 8 end-to-end API tests: sizes, add-ons, visibility, notes, order flow.

Run:  python tests/test_item_options.py

Uses the real Flask app + real PostgreSQL database through the test client.
Every test creates its own throwaway restaurant/user set, so it never disturbs
the live demo data.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app, db  # noqa: E402
from app.models import (  # noqa: E402
    Restaurant, User, Branch, RestaurantCategory, RestaurantItem,
    Customer, RestaurantTable,
)

PASS, FAIL = [], []


def check(name, condition, extra=''):
    if condition:
        PASS.append(name)
        print(f'  PASS  {name}')
    else:
        FAIL.append(name)
        print(f'  FAIL  {name} {extra}')


SUFFIX = str(abs(hash(os.getpid())) % 100000)
PWD = 'Test12345!'

app = create_app()
client = app.test_client()

with app.app_context():
    # A restaurant, its primary user, a branch, a category, a customer, a
    # table and one optionless item, all isolated by a unique suffix.
    restaurant = Restaurant(
        restaurant_name='OptTest', restaurant_name_ar='مطعم الاختبار',
        restaurant_name_en='OptTest', status='ACTIVE',
        created_by='test', updated_by='test')
    db.session.add(restaurant)
    db.session.flush()

    primary = User(username=f'opt_primary_{SUFFIX}', role='PRIMARY_USER',
                   restaurant_id=restaurant.id, status='ACTIVE',
                   created_by='test', updated_by='test')
    primary.set_password(PWD)
    db.session.add(primary)

    category = RestaurantCategory(
        restaurant_id=restaurant.id, category_name='Burgers',
        category_name_ar='برجر', category_name_en='Burgers',
        status='ACTIVE', display_order=0, created_by='test', updated_by='test')
    db.session.add(category)
    db.session.flush()

    branch = Branch(
        restaurant_id=restaurant.id, branch_name='Main',
        branch_name_ar='الرئيسي', branch_name_en='Main',
        status='ACTIVE', total_resources=5, created_by='test', updated_by='test')
    db.session.add(branch)
    db.session.flush()

    customer = Customer(name='Opt Test Customer', email=f'opt_cust_{SUFFIX}@test.com',
                        status='ACTIVE')
    customer.set_password(PWD)
    db.session.add(customer)
    db.session.flush()

    table = RestaurantTable(restaurant_id=restaurant.id, branch_id=branch.id,
                            table_number='T1', resource_type='TABLE',
                            resource_number=1, status='ACTIVE',
                            occupancy='AVAILABLE', created_by='test',
                            updated_by='test')
    db.session.add(table)

    plain_item = RestaurantItem(
        restaurant_id=restaurant.id, category_id=category.id,
        item_name='Plain Item', item_name_ar='صنف بسيط', item_name_en='Plain Item',
        price=50, status='ACTIVE', display_order=0,
        created_by='test', updated_by='test')
    db.session.add(plain_item)

    hidden_category = RestaurantCategory(
        restaurant_id=restaurant.id, category_name='Hidden',
        category_name_ar='مخفي', category_name_en='Hidden', status='ACTIVE',
        display_order=1, created_by='t', updated_by='t')
    db.session.add(hidden_category)
    db.session.commit()

    RID = restaurant.id
    CAT_ID = category.id
    HIDDEN_CAT_ID = hidden_category.id
    BRANCH_ID = branch.id
    TABLE_ID = table.id
    PLAIN_ITEM_ID = plain_item.id
    PRIMARY_USER = primary.username
    CUSTOMER_EMAIL = customer.email


def login_primary():
    client.post('/api/auth/logout')
    return client.post('/api/auth/login', json={
        'username': PRIMARY_USER, 'password': PWD})


def login_customer():
    client.post('/api/auth/logout')
    return client.post('/api/auth/login', json={
        'username': CUSTOMER_EMAIL, 'password': PWD})


def logout():
    client.post('/api/auth/logout')


# ======================================================================
print('=== 1. BILINGUAL BRANCH CREATION ===')
# ======================================================================
r = login_primary()
check('primary user login', r.status_code == 200, r.get_data(as_text=True)[:200])

r = client.post('/api/branches', json={'branch_name': 'Only One Language'})
check('branch without both languages rejected (400)', r.status_code == 400)

r = client.post('/api/branches', json={
    'branch_name_ar': 'فرع المهندسين', 'branch_name_en': 'Mohandessin Branch',
    'branch_code': 'MH1', 'address': 'Alexandria'})
check('bilingual branch created (201)', r.status_code == 201, r.get_data(as_text=True)[:200])
branch_json = (r.get_json() or {}).get('branch') or {}
check('branch_name_ar saved', branch_json.get('branch_name_ar') == 'فرع المهندسين')
check('branch_name_en saved', branch_json.get('branch_name_en') == 'Mohandessin Branch')
NEW_BRANCH_ID = branch_json.get('id')

r = client.get(f'/api/branches/{NEW_BRANCH_ID}')
returned = (r.get_json() or {}).get('branch') or {}
check('branch API returns both languages',
      returned.get('branch_name_ar') == 'فرع المهندسين'
      and returned.get('branch_name_en') == 'Mohandessin Branch')

# A partial update keeps the stored value for the language it omits; it must
# never silently copy one language over the other.
r = client.put(f'/api/branches/{NEW_BRANCH_ID}', json={'branch_name_en': 'Updated EN'})
kept = (r.get_json() or {}).get('branch') or {}
check('partial branch edit keeps the existing Arabic name',
      kept.get('branch_name_en') == 'Updated EN'
      and kept.get('branch_name_ar') == 'فرع المهندسين',
      f"ar={kept.get('branch_name_ar')} en={kept.get('branch_name_en')}")

r = client.put(f'/api/branches/{NEW_BRANCH_ID}', json={'branch_name_ar': '   '})
check('blank branch name rejected (400)', r.status_code == 400)

r = client.put(f'/api/branches/{NEW_BRANCH_ID}', json={
    'branch_name_ar': 'فرع معدّل', 'branch_name_en': 'Updated Branch'})
check('bilingual branch edit (200)', r.status_code == 200)
updated = (r.get_json() or {}).get('branch') or {}
check('branch edit persisted both languages',
      updated.get('branch_name_ar') == 'فرع معدّل'
      and updated.get('branch_name_en') == 'Updated Branch')

# ======================================================================
print('\n=== 2. SIZE CRUD (bilingual) ===')
# ======================================================================
r = client.post('/api/sizes', json={'name_ar': 'صغير'})
check('size without both languages rejected (400)', r.status_code == 400)

SIZE_IDS = {}
for key, ar, en in (('small', 'صغير', 'Small'),
                    ('medium', 'وسط', 'Medium'),
                    ('large', 'كبير', 'Large')):
    r = client.post('/api/sizes', json={'name_ar': ar, 'name_en': en})
    ok = r.status_code == 201
    check(f'size {en} created (201)', ok, r.get_data(as_text=True)[:200])
    if ok:
        SIZE_IDS[key] = (r.get_json() or {})['size']['id']

r = client.post('/api/sizes', json={'name_ar': 'صغير', 'name_en': 'Small'})
check('duplicate size rejected (400)', r.status_code == 400)

r = client.get(f'/api/sizes/restaurant/{RID}')
sizes = (r.get_json() or {}).get('sizes') or []
check('size list returns all 3', len(sizes) == 3, f'got {len(sizes)}')
check('size list carries both languages',
      all(s.get('name_ar') and s.get('name_en') for s in sizes))

# ======================================================================
print('\n=== 3. ADD-ON CRUD (bilingual) ===')
# ======================================================================
r = client.post('/api/addons', json={'name_en': 'Ketchup'})
check('add-on without both languages rejected (400)', r.status_code == 400)

ADDON_IDS = {}
for key, ar, en, price in (('ketchup', 'كاتشب', 'Ketchup', 5),
                           ('bbq', 'صلصة باربكيو', 'BBQ Sauce', 10),
                           ('cheese', 'جبنة إضافية', 'Extra Cheese', 25)):
    r = client.post('/api/addons', json={
        'name_ar': ar, 'name_en': en, 'price': price})
    ok = r.status_code == 201
    check(f'add-on {en} created (201)', ok, r.get_data(as_text=True)[:200])
    if ok:
        ADDON_IDS[key] = (r.get_json() or {})['add_on']['id']

r = client.post('/api/addons', json={
    'name_ar': 'اختبار', 'name_en': 'Test', 'price': -5})
check('negative add-on price rejected (400)', r.status_code == 400)

# ======================================================================
print('\n=== 4. ITEM WITH SIZES / ADD-ONS / LIMITS / NOTE / VISIBILITY ===')
# ======================================================================
r = client.post('/api/items', json={
    'category_id': CAT_ID,
    'item_name_ar': 'برجر Mushroom', 'item_name_en': 'Mushroom Burger Deluxe',
    'description_ar': 'وصف', 'description_en': 'Description',
    'price': 100,
    'sizes': [
        {'size_id': SIZE_IDS['small'], 'price': 100},
        {'size_id': SIZE_IDS['medium'], 'price': 130},
        {'size_id': SIZE_IDS['large'], 'price': 160},
    ],
    'add_ons': [ADDON_IDS['ketchup'], ADDON_IDS['bbq'], ADDON_IDS['cheese']],
    'min_addons': 0, 'max_addons': 2,
    'allow_customer_note': True,
    'is_visible_to_customer': True,
})
check('item with options created (201)', r.status_code == 201, r.get_data(as_text=True)[:300])
item_json = (r.get_json() or {}).get('item') or {}
ITEM_ID = item_json.get('id')
check('item has 3 sizes', len(item_json.get('sizes') or []) == 3)
check('item has 3 add-ons', len(item_json.get('add_ons') or []) == 3)
check('item max_addons stored as 2', item_json.get('max_addons') == 2)
check('item note flag stored', item_json.get('allow_customer_note') is True)
prices = {s['name_en']: s['price'] for s in (item_json.get('sizes') or [])}
check('item-specific size prices stored',
      prices.get('Small') == 100 and prices.get('Medium') == 130
      and prices.get('Large') == 160, str(prices))
check('item sizes are bilingual',
      all(s.get('name_ar') and s.get('name_en') for s in (item_json.get('sizes') or [])))

# --- validation of the submitted options themselves ---
r = client.post('/api/items', json={
    'category_id': CAT_ID, 'item_name_ar': 'x', 'item_name_en': 'y',
    'sizes': [{'size_id': 999999, 'price': 10}]})
check('unknown size id rejected (400)', r.status_code == 400)

r = client.post('/api/items', json={
    'category_id': CAT_ID, 'item_name_ar': 'x', 'item_name_en': 'y',
    'add_ons': [999999]})
check('unknown add-on id rejected (400)', r.status_code == 400)

r = client.post('/api/items', json={
    'category_id': CAT_ID, 'item_name_ar': 'x', 'item_name_en': 'y',
    'add_ons': [ADDON_IDS['ketchup']], 'max_addons': 5})
check('max_addons above available add-ons rejected (400)', r.status_code == 400)

r = client.post('/api/items', json={
    'category_id': CAT_ID, 'item_name_ar': 'x', 'item_name_en': 'y',
    'add_ons': [ADDON_IDS['ketchup']], 'min_addons': 3, 'max_addons': 3})
check('min_addons above available add-ons rejected (400)', r.status_code == 400)

r = client.post('/api/items', json={
    'category_id': CAT_ID, 'item_name_ar': 'x', 'item_name_en': 'y',
    'min_addons': 3, 'max_addons': 1})
check('min > max rejected (400)', r.status_code == 400)

# --- updating options in place must not duplicate rows ---
r = client.put(f'/api/items/{ITEM_ID}', json={
    'sizes': [{'size_id': SIZE_IDS['medium'], 'price': 135},
              {'size_id': SIZE_IDS['large'], 'price': 165}],
    'add_ons': [ADDON_IDS['bbq'], ADDON_IDS['cheese']],
    'min_addons': 0, 'max_addons': 2,
})
check('item options updated (200)', r.status_code == 200, r.get_data(as_text=True)[:200])
upd = (r.get_json() or {}).get('item') or {}
check('sizes replaced without duplicates', len(upd.get('sizes') or []) == 2,
      f"got {len(upd.get('sizes') or [])}")
check('add-ons replaced without duplicates', len(upd.get('add_ons') or []) == 2)
upd_prices = {s['name_en']: s['price'] for s in (upd.get('sizes') or [])}
check('updated size prices persisted',
      upd_prices.get('Medium') == 135 and upd_prices.get('Large') == 165, str(upd_prices))

# restore the full configuration for the ordering tests
r = client.put(f'/api/items/{ITEM_ID}', json={
    'sizes': [{'size_id': SIZE_IDS['small'], 'price': 100},
              {'size_id': SIZE_IDS['medium'], 'price': 130},
              {'size_id': SIZE_IDS['large'], 'price': 160}],
    'add_ons': [ADDON_IDS['ketchup'], ADDON_IDS['bbq'], ADDON_IDS['cheese']],
    'min_addons': 0, 'max_addons': 2, 'allow_customer_note': True,
    'is_visible_to_customer': True,
})
check('full option set restored', r.status_code == 200)

# --- an item with NO options keeps working exactly as before ---
r = client.get(f'/api/items/restaurant/{RID}')
plain = next((i for i in (r.get_json() or {}).get('items', [])
              if i['id'] == PLAIN_ITEM_ID), None)
check('optionless item still listed for restaurant users', plain is not None)
check('optionless item has empty sizes', (plain or {}).get('sizes') == [])
check('optionless item has empty add-ons', (plain or {}).get('add_ons') == [])
check('optionless item max_addons is None (unlimited)',
      (plain or {}).get('max_addons') is None)

# --- a hidden item ---
r = client.post('/api/items', json={
    'category_id': HIDDEN_CAT_ID,
    'item_name_ar': 'مخفي', 'item_name_en': 'Secret Item',
    'price': 20, 'is_visible_to_customer': False})
check('hidden item created (201)', r.status_code == 201)
HIDDEN_ITEM_ID = ((r.get_json() or {}).get('item') or {}).get('id')

# ======================================================================
print('\n=== 5. CUSTOMER MENU ===')
# ======================================================================
logout()
r = login_customer()
check('customer login', r.status_code == 200, r.get_data(as_text=True)[:200])

r = client.get(f'/api/menu/restaurant/{RID}/branch/{BRANCH_ID}')
menu = r.get_json() or {}
all_items = [i for c in (menu.get('categories') or []) for i in (c.get('items') or [])]
ids = [i['id'] for i in all_items]
check('hidden item absent from customer menu', HIDDEN_ITEM_ID not in ids)
check('visible item present in customer menu', ITEM_ID in ids)
check('optionless item present in customer menu', PLAIN_ITEM_ID in ids)

m_item = next((i for i in all_items if i['id'] == ITEM_ID), {})
check('menu exposes 3 sizes', len(m_item.get('sizes') or []) == 3)
check('menu exposes 3 add-ons', len(m_item.get('add_ons') or []) == 3)
check('menu exposes selection limits',
      m_item.get('min_addons') == 0 and m_item.get('max_addons') == 2)
check('menu exposes note flag', m_item.get('allow_customer_note') is True)
check('menu sizes bilingual',
      all(s.get('name_ar') and s.get('name_en') for s in (m_item.get('sizes') or [])))
check('menu add-ons bilingual',
      all(a.get('name_ar') and a.get('name_en') for a in (m_item.get('add_ons') or [])))

# a customer must not be able to use the restaurant-user option endpoints
r = client.post('/api/sizes', json={'name_ar': 'محرم', 'name_en': 'Forbidden'})
check('customer blocked from creating sizes (403)', r.status_code == 403)
r = client.post('/api/addons', json={'name_ar': 'محرم', 'name_en': 'Forbidden'})
check('customer blocked from creating add-ons (403)', r.status_code == 403)

# ======================================================================
print('\n=== 6. ORDER VALIDATION (server-side) ===')
# ======================================================================
def place_order(items_payload):
    return client.post('/api/orders', json={
        'restaurant_id': RID, 'branch_id': BRANCH_ID,
        'resource_id': TABLE_ID, 'items': items_payload})


with app.app_context():
    from app.models import Customer, CustomerOrder, CustomerOrderItem, CustomerSession
    CUSTOMER_ID = Customer.query.filter_by(email=CUSTOMER_EMAIL).first().id


def reset_customer_state():
    """Clear any active order/session so each order test starts clean.

    Order items are deleted explicitly (not just detached from the collection)
    so their order_id is never set to NULL and the add-on snapshots are removed.
    """
    with app.app_context():
        orders = CustomerOrder.query.filter_by(customer_id=CUSTOMER_ID).all()
        for o in orders:
            for oi in list(o.items):
                oi.add_ons.clear()
                db.session.delete(oi)
            o.status = 'CANCELLED'
        db.session.commit()
        CustomerSession.query.filter_by(customer_id=CUSTOMER_ID).delete(
            synchronize_session=False)
        db.session.commit()
        t = RestaurantTable.query.get(TABLE_ID)
        t.occupancy = 'AVAILABLE'
        t.active_order_id = None
        t.reserved_by_customer_id = None
        t.reserved_at = None
        db.session.commit()


reset_customer_state()
r = place_order([{'item_id': ITEM_ID, 'quantity': 1,
                  'size_id': 999999, 'note': 'x'}])
check('unknown size id in order rejected (400)', r.status_code == 400)

reset_customer_state()
r = place_order([{'item_id': PLAIN_ITEM_ID, 'quantity': 1,
                  'size_id': SIZE_IDS['small']}])
check('size not attached to this item rejected (400)', r.status_code == 400)

r = place_order([{'item_id': ITEM_ID, 'quantity': 1, 'add_ons': [999999]}])
check('unknown add-on id in order rejected (400)', r.status_code == 400)

reset_customer_state()
r = place_order([{'item_id': ITEM_ID, 'quantity': 1,
                  'add_ons': [ADDON_IDS['ketchup'], ADDON_IDS['bbq'],
                              ADDON_IDS['cheese']]}])
check('exceeding max_addons rejected (400)', r.status_code == 400)

# Duplicated ids must collapse to one selection, never inflate the count to
# bypass max_addons, and never double-charge the surcharge.
reset_customer_state()
r = place_order([{'item_id': ITEM_ID, 'quantity': 1,
                  'add_ons': [ADDON_IDS['bbq'], ADDON_IDS['bbq'], ADDON_IDS['bbq']]}])
check('duplicate add-on ids accepted but counted once (201)', r.status_code == 201,
      r.get_data(as_text=True)[:200])
if r.status_code == 201:
    dup_item = (((r.get_json() or {}).get('order') or {}).get('items') or [{}])[0]
    check('duplicate add-on ids collapse to a single selection',
          len(dup_item.get('add_ons') or []) == 1,
          str(len(dup_item.get('add_ons') or [])))
    check('duplicate add-on ids are charged only once (100 + 10)',
          dup_item.get('subtotal') == 110, str(dup_item.get('subtotal')))
    reset_customer_state()

reset_customer_state()
r = place_order([{'item_id': HIDDEN_ITEM_ID, 'quantity': 1}])
check('hidden item cannot be ordered (400)', r.status_code == 400)

reset_customer_state()
r = place_order([{'item_id': PLAIN_ITEM_ID, 'quantity': 1,
                  'note': 'no onions please'}])
check('note on a no-note item does not break the order (201)', r.status_code == 201,
      r.get_data(as_text=True)[:200])
if r.status_code == 201:
    ni = ((r.get_json() or {})['order']['items'] or [{}])[0]
    check('note dropped when item disallows comments', not ni.get('customer_note'))

# ======================================================================
print('\n=== 7. VALID ORDER: PRICE + SNAPSHOTS ===')
# ======================================================================
# The tampered-payload order is placed FIRST, because each new order needs a
# reset (only one active order per customer is allowed) and the reset would
# otherwise delete the snapshot order we assert on in section 8.
reset_customer_state()
r = place_order([{'item_id': ITEM_ID, 'quantity': 1,
                  'size_id': SIZE_IDS['large'], 'add_ons': [ADDON_IDS['bbq']],
                  'price': 0.01, 'subtotal': 0.01, 'unit_price': 0.01,
                  'add_on_prices': {str(ADDON_IDS['bbq']): 0.01}}])
check('order accepted despite tampered prices (201)', r.status_code == 201)
t_item = (((r.get_json() or {}).get('order') or {}).get('items') or [{}])[0]
check('server ignored client-sent price (160 + 10 = 170)',
      t_item.get('subtotal') == 170, str(t_item.get('subtotal')))
check('server ignored client-sent add-on price',
      (t_item.get('add_ons') or [{}])[0].get('price') == 10,
      str((t_item.get('add_ons') or [{}])[0].get('price')))

# Now the reference order whose snapshots section 8 re-checks.
# 2 x Large (160) + BBQ (10) + Extra Cheese (25) = 195 each -> 390 subtotal
reset_customer_state()
r = place_order([{'item_id': ITEM_ID, 'quantity': 2,
                  'size_id': SIZE_IDS['large'],
                  'add_ons': [ADDON_IDS['bbq'], ADDON_IDS['cheese']],
                  'note': 'No onions please'}])
check('valid order with size + add-ons + note created (201)', r.status_code == 201,
      r.get_data(as_text=True)[:300])

order = ((r.get_json() or {}).get('order') or {})
ORDER_ID = order.get('id')
o_item = (order.get('items') or [{}])[0]
check('order item snapshots the size (Large)',
      o_item.get('size_name_en') == 'Large', str(o_item.get('size_name_en')))
check('order item snapshots the Arabic size too',
      o_item.get('size_name_ar') == 'كبير', str(o_item.get('size_name_ar')))
check('order item snapshots the size price (160)',
      o_item.get('size_price') == 160, str(o_item.get('size_price')))
check('order item keeps its 2 selected add-ons', len(o_item.get('add_ons') or []) == 2)
ao_prices = sorted(a['price'] for a in (o_item.get('add_ons') or []))
check('add-on prices snapshotted (10, 25)', ao_prices == [10.0, 25.0], str(ao_prices))
check('add-on names snapshotted bilingually',
      all(a.get('name_ar') and a.get('name_en') for a in (o_item.get('add_ons') or [])))
check('customer note preserved on the order item',
      o_item.get('customer_note') == 'No onions please', str(o_item.get('customer_note')))
check('line subtotal computed server-side (2 x 195 = 390)',
      o_item.get('subtotal') == 390, str(o_item.get('subtotal')))
check('order subtotal matches (390)', order.get('subtotal_before_vat') == 390,
      str(order.get('subtotal_before_vat')))

# ======================================================================
print('\n=== 8. HISTORICAL ORDERS ARE IMMUTABLE ===')
# ======================================================================
login_primary()
r = client.put(f'/api/items/{ITEM_ID}', json={
    'sizes': [{'size_id': SIZE_IDS['small'], 'price': 111},
              {'size_id': SIZE_IDS['medium'], 'price': 222},
              {'size_id': SIZE_IDS['large'], 'price': 999}],
    'add_ons': [ADDON_IDS['ketchup'], ADDON_IDS['bbq'], ADDON_IDS['cheese']],
    'min_addons': 0, 'max_addons': 2})
check('prices changed after the order (200)', r.status_code == 200)
r = client.put(f'/api/addons/{ADDON_IDS["bbq"]}', json={'price': 777})
check('add-on repriced after the order (200)', r.status_code == 200)
r = client.delete(f'/api/addons/{ADDON_IDS["bbq"]}')
check('add-on disabled after the order (200)', r.status_code == 200)

r = client.get(f'/api/orders/{ORDER_ID}')
old = (r.get_json() or {}).get('order') or {}
old_item = (old.get('items') or [{}])[0]
check('historical order keeps the ORIGINAL size price (160)',
      old_item.get('size_price') == 160, str(old_item.get('size_price')))
old_ao = {a['name_en']: a['price'] for a in (old_item.get('add_ons') or [])}
check('historical order keeps the ORIGINAL add-on prices (10 / 25)',
      old_ao.get('BBQ Sauce') == 10 and old_ao.get('Extra Cheese') == 25, str(old_ao))
check('historical order keeps the ORIGINAL subtotal (390)',
      old_item.get('subtotal') == 390, str(old_item.get('subtotal')))
check('historical order keeps the customer note',
      old_item.get('customer_note') == 'No onions please')

r = client.get(f'/api/orders/restaurant/{RID}')
dash_order = next((o for o in ((r.get_json() or {}).get('orders') or [])
                   if o.get('id') == ORDER_ID), None)
check('restaurant dashboard returns the order', dash_order is not None)
d_item = ((dash_order or {}).get('items') or [{}])[0]
check('restaurant dashboard shows the size', d_item.get('size_name_en') == 'Large')
check('restaurant dashboard shows the add-ons', len(d_item.get('add_ons') or []) == 2)
check('restaurant dashboard shows the note',
      d_item.get('customer_note') == 'No onions please')
check('restaurant dashboard shows original prices',
      d_item.get('size_price') == 160 and d_item.get('subtotal') == 390)

r = client.get(f'/api/menu/restaurant/{RID}/branch/{BRANCH_ID}')
m2_item = next((i for c in ((r.get_json() or {}).get('categories') or [])
                for i in (c.get('items') or []) if i['id'] == ITEM_ID), {})
check('disabled add-on removed from the customer menu',
      ADDON_IDS['bbq'] not in [a['add_on_id'] for a in (m2_item.get('add_ons') or [])])
check('repriced size shows the NEW price in the menu',
      any(s['name_en'] == 'Large' and s['price'] == 999
          for s in (m2_item.get('sizes') or [])))

logout()
r = login_customer()
reset_customer_state()
r = place_order([{'item_id': ITEM_ID, 'quantity': 1, 'add_ons': [ADDON_IDS['bbq']]}])
check('ordering a now-disabled add-on is rejected (400)', r.status_code == 400)

# ======================================================================
print('\n=== 9. CLEANUP ===')
# ======================================================================
logout()
with app.app_context():
    from app.models import (CustomerOrder, CustomerOrderItem, OrderStatusHistory,
                            CustomerSession, ItemSize, ItemAddOn, RestaurantAddOn,
                            RestaurantSize, Branch, Customer, AuditLog, RestaurantItem)
    oids = [o.id for o in CustomerOrder.query.filter_by(restaurant_id=RID).all()]
    for oi in CustomerOrderItem.query.filter(
            CustomerOrderItem.order_id.in_(oids or [0])).all():
        oi.add_ons.clear()
    CustomerOrderItem.query.filter(
        CustomerOrderItem.order_id.in_(oids or [0])).delete(synchronize_session=False)
    OrderStatusHistory.query.filter(
        OrderStatusHistory.order_id.in_(oids or [0])).delete(synchronize_session=False)
    CustomerOrder.query.filter(CustomerOrder.restaurant_id == RID).delete(
        synchronize_session=False)
    CustomerSession.query.filter(CustomerSession.restaurant_id == RID).delete(
        synchronize_session=False)

    item_ids = [i.id for i in db.session.query(RestaurantItem.id).filter(
        RestaurantItem.restaurant_id == RID)]
    ItemSize.query.filter(ItemSize.item_id.in_(item_ids or [0])).delete(
        synchronize_session=False)
    ItemAddOn.query.filter(ItemAddOn.item_id.in_(item_ids or [0])).delete(
        synchronize_session=False)
    RestaurantItem.query.filter(RestaurantItem.restaurant_id == RID).delete(
        synchronize_session=False)
    RestaurantCategory.query.filter(RestaurantCategory.restaurant_id == RID).delete(
        synchronize_session=False)
    RestaurantAddOn.query.filter(RestaurantAddOn.restaurant_id == RID).delete(
        synchronize_session=False)
    RestaurantSize.query.filter(RestaurantSize.restaurant_id == RID).delete(
        synchronize_session=False)
    RestaurantTable.query.filter(RestaurantTable.restaurant_id == RID).delete(
        synchronize_session=False)
    Branch.query.filter(Branch.restaurant_id == RID).delete(synchronize_session=False)
    User.query.filter(User.restaurant_id == RID).delete(synchronize_session=False)
    Customer.query.filter(Customer.email == CUSTOMER_EMAIL).delete(
        synchronize_session=False)
    AuditLog.query.filter(AuditLog.restaurant_id == RID).delete(
        synchronize_session=False)
    Restaurant.query.filter(Restaurant.id == RID).delete(synchronize_session=False)
    db.session.commit()
print('  test fixture data removed')

print('\n' + '=' * 60)
print(f'PASSED: {len(PASS)}   FAILED: {len(FAIL)}')
if FAIL:
    print('\nFAILURES:')
    for f in FAIL:
        print('  - ' + f)
print('=' * 60)
sys.exit(1 if FAIL else 0)
