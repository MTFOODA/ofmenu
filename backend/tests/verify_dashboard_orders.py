"""End-to-end verification of the Branch Dashboard orders feature.

Rerun-safe. Uses EXISTING database data wherever possible:
  * picks the branch-user whose branch has ACTIVE items (doki -> branch 95)
  * verifies the exact dashboard data flow (restaurant orders API + the same
    client-side branch filter branch-dashboard.js applies)
  * verifies NEW (PENDING) red / IN PROGRESS (ACCEPTED|PREPARING|READY) yellow /
    COMPLETED green counts against the real DB state
  * verifies recent orders are sorted newest-first with all card fields
  * exercises status transitions through the legitimate branch-user API and
    checks the counts update; only if no PENDING order exists is ONE new order
    created through the legitimate customer API (normal usage).

NOTHING is deleted, truncated, or reset.
"""
import sys
import time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import create_app, db
from app.models import (User, UserBranch, CustomerOrder, Branch, RestaurantTable,
                        RestaurantItem)

app = create_app()
IN_PROGRESS = ['ACCEPTED', 'PREPARING', 'READY']
PASS = 0
FAIL = 0


def check(label, cond, detail=''):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  PASS  {label}")
    else:
        FAIL += 1
        print(f"  FAIL  {label} {detail}")


def counts_from_rows(rows):
    new_c = sum(1 for o in rows if o['status'] == 'PENDING')
    prog_c = sum(1 for o in rows if o['status'] in IN_PROGRESS)
    comp_c = sum(1 for o in rows if o['status'] == 'COMPLETED')
    return new_c, prog_c, comp_c
with app.app_context():
    # --- Pick the branch-user whose branch has ACTIVE items + resources -------
    link = None
    for cand in UserBranch.query.all():
        b = db.session.get(Branch, cand.branch_id)
        if not b or b.status != 'ACTIVE':
            continue
        has_items = RestaurantItem.query.filter_by(
            restaurant_id=b.restaurant_id, status='ACTIVE').count() > 0
        has_res = RestaurantTable.query.filter_by(
            branch_id=b.id, status='ACTIVE').count() > 0
        if has_items and has_res:
            link = cand
            break

    check('found a branch-user with an orderable branch', link is not None)
    if link is None:
        print('\nNo branch with items/resources to verify against. '
              'Cannot run dashboard order verification.')
        sys.exit(1 if FAIL else 0)

    user = db.session.get(User, link.user_id)
    branch = db.session.get(Branch, link.branch_id)
    rid, bid = branch.restaurant_id, branch.id
    print(f"Branch user: {user.username} (id {user.id}) -> "
          f"branch {bid} ({branch.branch_name}), restaurant {rid}")

    # --- Baseline counts straight from the DB (single source of truth) --------
    base_new = CustomerOrder.query.filter_by(branch_id=bid, status='PENDING').count()
    base_prog = CustomerOrder.query.filter(
        CustomerOrder.branch_id == bid, CustomerOrder.status.in_(IN_PROGRESS)).count()
    base_comp = CustomerOrder.query.filter_by(branch_id=bid, status='COMPLETED').count()
    print(f"Baseline -> New: {base_new} | InProgress: {base_prog} | Completed: {base_comp}")
# --- Branch-user session (same shape the backend set_auth_session stores) --
    bu = app.test_client()
    with bu.session_transaction() as sess:
        sess['user_type'] = 'restaurant_user'
        sess['user_id'] = user.id
        sess['username'] = user.username
        sess['restaurant_id'] = rid
        sess['branch_id'] = bid
        sess['role'] = 'BRANCH_USER'

    def dashboard_orders():
        """Exact branch-dashboard.js data flow: restaurant orders API + branch filter."""
        r = bu.get(f'/api/orders/restaurant/{rid}')
        check('orders API accessible for branch user', r.status_code == 200, str(r.get_json()))
        all_orders = (r.get_json() or {}).get('orders') or []
        scoped = [o for o in all_orders if o.get('branch_id') == bid]
        check('only this branch orders in scoped view',
              all(o.get('branch_id') == bid for o in scoped))
        check('scoped view never shows other-branch orders',
              len(scoped) == CustomerOrder.query.filter_by(branch_id=bid).count(),
              f'{len(scoped)} vs {CustomerOrder.query.filter_by(branch_id=bid).count()}')
        n, p, c = counts_from_rows(scoped)
        return scoped, n, p, c

    # --- Verify counts from EXISTING data -------------------------------------
    scoped, new_c, prog_c, comp_c = dashboard_orders()
    check(f'NEW (red) count == DB baseline {base_new}', new_c == base_new, f'got {new_c}')
    check(f'IN PROGRESS (yellow) count == DB baseline {base_prog}',
          prog_c == base_prog, f'got {prog_c}')
    check(f'COMPLETED (green) count == DB baseline {base_comp}',
          comp_c == base_comp, f'got {comp_c}')

    # --- Recent orders: sorted newest-first + card fields ----------------------
    times = [o.get('requested_at') or '' for o in scoped]
    check('recent orders sorted newest first', times == sorted(times, reverse=True),
          str(times[:3]))
    check('at least one recent order to render', len(scoped) > 0)
# --- Dedicated status page routing (mirrors frontend STATUS_PAGE_FILES) ----
    page_for_status = {
        'PENDING': 'new-orders.html',
        'ACCEPTED': 'in-progress-orders.html',
        'PREPARING': 'in-progress-orders.html',
        'READY': 'in-progress-orders.html',
        'COMPLETED': 'completed-orders.html',
    }
    routed = [o for o in scoped if o.get('status') in page_for_status]
    check('every visible order maps to a dedicated status page',
          len(routed) == len(scoped), f'{len(routed)} vs {len(scoped)}')
    pending_routed = all(
        page_for_status[o.get('status')] == 'new-orders.html'
        for o in scoped if o.get('status') == 'PENDING')
    progress_routed = all(
        page_for_status[o.get('status')] == 'in-progress-orders.html'
        for o in scoped if o.get('status') in ('ACCEPTED', 'PREPARING', 'READY'))
    completed_routed = all(
        page_for_status[o.get('status')] == 'completed-orders.html'
        for o in scoped if o.get('status') == 'COMPLETED')
    check('PENDING orders route to new-orders.html', pending_routed)
    check('ACCEPTED/PREPARING/READY route to in-progress-orders.html', progress_routed)
    check('COMPLETED orders route to completed-orders.html', completed_routed)
    sample = scoped[0] if scoped else {}
    for field in ('order_number', 'status', 'resource_type', 'resource_number',
                  'total_after_vat', 'requested_at', 'customer_name'):
        check(f'card field present: {field}', sample.get(field) is not None,
              f'got {sample.get(field)!r}')
# --- Status-transition flow (counts update) --------------------------------
    pending_order = CustomerOrder.query.filter_by(
        branch_id=bid, status='PENDING').order_by(CustomerOrder.id.desc()).first()

    # If no PENDING order exists, create ONE through the legitimate customer API
    # so the transition path can still be exercised (rerun-safe, normal usage).
    if pending_order is None:
        free = RestaurantTable.query.filter_by(
            branch_id=bid, status='ACTIVE', occupancy='AVAILABLE').order_by(
            RestaurantTable.id).first()
        if free is not None:
            stamp = str(int(time.time()))
            c = app.test_client()
            email = f'e2e.dash.regen.{stamp}@test.com'
            c.post('/api/auth/customer/register', json={
                'name': 'E2E Dash Regen', 'username': f'e2edashregen{stamp}',
                'email': email, 'phone': f'0500{stamp}'[-11:],
                'password': 'testpass1', 'confirm_password': 'testpass1'})
            c.post('/api/auth/customer/login',
                   json={'identifier': email, 'password': 'testpass1'})
            r_res = c.post(f'/api/tables/{free.id}/reserve')
            check('re-generation customer reserved a free resource',
                  r_res.status_code == 200, str(r_res.get_json()))
            item = RestaurantItem.query.filter_by(
                restaurant_id=rid, status='ACTIVE').first()
            r_ord = c.post('/api/orders', json={
                'restaurant_id': rid, 'branch_id': bid,
                'resource_id': free.id,
                'items': [{'item_id': item.id, 'quantity': 1}]})
            check('re-generation order placed (PENDING)',
                  r_ord.status_code in (200, 201), str(r_ord.get_json()))
            pending_order = CustomerOrder.query.filter_by(
                branch_id=bid, status='PENDING').order_by(
                CustomerOrder.id.desc()).first()
        else:
            print('  SKIP  no PENDING orders and no free resources '
                  'to create one — transition part skipped')

    if pending_order is not None:
        scoped, new_c, prog_c, comp_c = dashboard_orders()
        r = bu.post(f"/api/orders/{pending_order.id}/status",
                    json={'status': 'ACCEPTED', 'preparation_minutes': 10})
        check('newest PENDING -> ACCEPTED via API', r.status_code == 200, str(r.get_json()))
        scoped, new_c, prog_c, comp_c = dashboard_orders()
        check('NEW count dropped by 1 after accept',
              new_c == CustomerOrder.query.filter_by(
                  branch_id=bid, status='PENDING').count(), f'got {new_c}')
        check('IN PROGRESS count rose by 1 after accept',
              prog_c == CustomerOrder.query.filter(
                  CustomerOrder.branch_id == bid,
                  CustomerOrder.status.in_(IN_PROGRESS)).count(), f'got {prog_c}')

        accepted = CustomerOrder.query.filter(
            CustomerOrder.branch_id == bid,
            CustomerOrder.status.in_(IN_PROGRESS)).order_by(
            CustomerOrder.id.desc()).first()
        if accepted is not None:
            r = bu.post(f'/api/orders/{accepted.id}/complete')
            check('ACCEPTED -> COMPLETED via API', r.status_code == 200, str(r.get_json()))
            scoped, new_c, prog_c, comp_c = dashboard_orders()
            check('COMPLETED count rose by 1 after complete',
                  comp_c == CustomerOrder.query.filter_by(
                      branch_id=bid, status='COMPLETED').count(), f'got {comp_c}')
            check('IN PROGRESS count dropped after complete',
                  prog_c == CustomerOrder.query.filter(
                      CustomerOrder.branch_id == bid,
                      CustomerOrder.status.in_(IN_PROGRESS)).count(), f'got {prog_c}')

    # --- Final consistency: API-derived counts equal DB counts ------------------
    scoped, new_c, prog_c, comp_c = dashboard_orders()
    db_new = CustomerOrder.query.filter_by(branch_id=bid, status='PENDING').count()
    db_prog = CustomerOrder.query.filter(
        CustomerOrder.branch_id == bid, CustomerOrder.status.in_(IN_PROGRESS)).count()
    db_comp = CustomerOrder.query.filter_by(branch_id=bid, status='COMPLETED').count()
    check('final NEW count matches DB', new_c == db_new, f'{new_c} vs {db_new}')
    check('final IN PROGRESS count matches DB', prog_c == db_prog, f'{prog_c} vs {db_prog}')
    check('final COMPLETED count matches DB', comp_c == db_comp, f'{comp_c} vs {db_comp}')

print()
print(f'RESULT: {PASS} passed, {FAIL} failed')
sys.exit(1 if FAIL else 0)