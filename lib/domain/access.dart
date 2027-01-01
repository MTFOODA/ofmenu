/// Dashboard destinations and customer-only intermediate screens.
const _pages = {
  'admin': {'home', 'restaurants', 'account'},
  'owner': {
    'home',
    'catalog',
    'branches',
    'info',
    'people',
    'attendance',
    'menu',
    'account',
  },
  'branch': {
    'home',
    'availability',
    'people',
    'layout',
    'menu',
    'orders',
    'account',
  },
  'employee': {'home', 'orders', 'account'},
  'customer': {'home', 'menu', 'cart', 'orders', 'account'},
};
bool canOpen(String role, String page) => _pages[role]?.contains(page) ?? false;
