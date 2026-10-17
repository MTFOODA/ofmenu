# -*- coding: utf-8 -*-
"""Audit JS files for hardcoded UI-facing strings (CamelCase English words)."""
import io, os, re

ROOT = r'D:\MTFOODA\full stack & python\full stack\Menu'

FILES = [
    'menu/menu.js', 'cart/cart.js', 'customer-orders/customer-orders.js',
    'restaurant-select/restaurant-select.js', 'branch-select/branch-select.js',
    'resource-select/resource-select.js', 'tables-chairs/tables-chairs.js',
    'branch-menu-preview/branch-menu-preview.js', 'branch-availability/branch-availability.js',
    'branch-management/branch-management.js', 'restaurant-info/restaurant-info.js',
    'restaurant-users/restaurant-users.js', 'branch-users/branch-users.js',
    'user-info/user-info.js', 'orders/orders.js', 'orders/new-orders.js',
    'orders/in-progress-orders.js', 'orders/completed-orders.js',
    'menu-management/menu-management.js', 'dashboard/dashboard.js',
    'branch-dashboard/branch-dashboard.js', 'admin/admin_dashboard/admin.js',
]

# words that are keys/sample values, not UI text
SKIP = re.compile(r'^(PRIMARY|BRANCH|ADMIN|CUSTOMER|ACTIVE|PENDING|ACCEPTED|PREPARING|READY|COMPLETED|CANCELLED|OCCUPIED|AVAILABLE|SELECTED|CLOSED|OPEN|EN|AR|LTR|RTL|EGP|USD|PHP|ID|URL)$')
# sample/placeholder single words
SKIP2 = {'Pizza', 'Table', 'Chair', 'Delete', 'Edit', 'Save', 'Cancel'}

for rel in FILES:
    p = os.path.join(ROOT, *rel.split('/'))
    if not os.path.exists(p):
        print('MISSING', rel)
        continue
    s = io.open(p, encoding='utf-8').read()
    # strip comments and strings we can tolerate: keep it simple - find double-quoted strings and single-quoted short ones
    found = {}
    for q in ('"', "'"):
        # pattern for quoted literal with 3+ words starting w/ capital or containing spaces
        pat = re.compile(q + r'((?:[A-Z][a-zA-Z0-9]*\s+){1,6}[A-Za-z0-9?%:.,!-]+)' + q)
        for m in pat.finditer(s):
            txt = m.group(1).strip()
            if len(txt) < 4 or SKIP.fullmatch(txt) or txt in SKIP2:
                continue
            if any(x in txt for x in ('${', 'data-', 'http', '<', '>', 'color:', '#')):
                continue
            found.setdefault(txt, 0)
            found[txt] += 1
    if found:
        print(f'--- {rel}')
        for k, v in sorted(found.items()):
            print(f'   x{v}  "{k}"')