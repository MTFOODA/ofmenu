/**
 * src/pages/restaurant/RestaurantDashboardPage.jsx
 * ---------------------------------------------------------------------------
 * React port of dashboard/dashboard.html + dashboard.js (PRIMARY_USER home).
 * • Guard: only PRIMARY_USER may stay; BRANCH_USER is bounced to /branch by
 *   the role guard; everyone else to login.
 * • Live statistics (GET /restaurants/<id>/dashboard-stats) and recent orders
 *   (GET /orders/restaurant/<id>) — identical endpoints and shapes.
 * • Sidebar sections link to their React routes (Phase 2).
 */
import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import DashboardLayout from '../../components/DashboardLayout.jsx';
import { Loading, ErrorBox, EmptyState } from '../../components/states.jsx';
import { API } from '../../api/endpoints.js';
import { useAuth } from '../../context/AuthContext.jsx';
import { useI18n } from '../../context/I18nContext.jsx';
import { RequireRole } from '../../routes/guards.jsx';

const RESTAURANT_NAV = [
  { id: 'dashboard', labelKey: 'restaurant.nav.dashboard', icon: '📊', to: '/restaurant', end: true },
  { id: 'menu',      labelKey: 'shared.manage_menu',       icon: '📋', to: '/restaurant/menu' },
  { id: 'branches',  labelKey: 'shared.branches',          icon: '🏬', to: '/restaurant/branches' },
  { id: 'restaurant-users', labelKey: 'shared.restaurant_users', icon: '👥', to: '/restaurant/restaurant-users' },
  { id: 'branch-users',     labelKey: 'shared.branch_users',     icon: '🧑‍💼', to: '/restaurant/branch-users' },
  { id: 'user-info',        labelKey: 'shared.user_info',         icon: '🔐', to: '/restaurant/user-info' },
  { id: 'restaurant-info',  labelKey: 'shared.restaurant_info',   icon: 'ℹ️', to: '/restaurant/restaurant-info' },
  { id: 'orders',           labelKey: 'shared.orders',            icon: '📦', to: '/restaurant/orders' }
];

const STAT_CARDS = [
  { key: 'shared.restaurant_users', valueKey: 'restaurant_users', icon: '👥', to: '/restaurant/restaurant-users' },
  { key: 'shared.branch_users',     valueKey: 'branch_users',     icon: '🧑‍💼', to: '/restaurant/branch-users' },
  { key: 'restaurant.section.categories', valueKey: 'categories', icon: '📂', to: '/restaurant/menu' },
  { key: 'restaurant.section.items',      valueKey: 'items',      icon: '🍽', to: '/restaurant/menu' },
  { key: 'shared.orders',                  valueKey: 'orders',     icon: '📦', to: '/restaurant/orders' }
];

const ORDER_ROW_HREF = '/restaurant/orders';

function statCard(c, t) {
  return (
    <Link key={c.key} className="stat-card" to={c.to}>
      <span className="stat-icon" aria-hidden="true">{c.icon}</span>
      <span className="stat-label">{t(c.key)}</span>
      <span className="stat-value">{c.value}</span>
    </Link>
  );
}

export function RestaurantStatsCards({ stats, t }) {
  if (!stats) return null;
  return (
    <div className="stats-grid">
      {STAT_CARDS.map((c) => statCard({ ...c, value: stats[c.valueKey] || 0 }, t))}
    </div>
  );
}

function orderRow(o, t) {
  return (
    <Link key={o.id} className="admin-row clickable" to={ORDER_ROW_HREF}>
      <strong>{o.order_number || `${t('shared.order_num')}${o.id}`}</strong>
      <span className={`status-pill ${o.status}`}>{o.status}</span>
      <span>{o.customer_name || t('shared.customer')}</span>
      <span className="text-muted">{t('shared.table_chair')} {o.table_number || '—'}</span>
      <span className="text-muted">
        {o.created_at ? new Date(o.created_at).toLocaleDateString() : ''}
      </span>
    </Link>
  );
}

function RestaurantDashboardHome() {
  const { user } = useAuth();
  const { t } = useI18n();
  const restaurantId = user?.restaurant_id;

  const [stats, setStats] = useState(null);
  const [orders, setOrders] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!restaurantId) return undefined;
    let alive = true;
    (async () => {
      try {
        const res = await API.restaurantDashboardStats(restaurantId);
        if (alive) setStats((res && res.stats) || {});
      } catch (e) {
        if (alive) setError(e.message || 'Failed to load dashboard statistics.');
      }
      try {
        const data = await API.restaurantOrders(restaurantId);
        if (alive) setOrders((data && data.orders) || []);
      } catch (e) {
        if (alive) setOrders({ error: e.message || t('shared.failed_load_orders') });
      }
    })();
    return () => { alive = false; };
  }, [restaurantId, t]);

  return (
    <>
      <RestaurantStatsCards stats={stats} t={t} />

      {error ? <ErrorBox>{error}</ErrorBox> : null}

      <div className="admin-section">
        <h2>{t('shared.recent_orders')}</h2>
        <div id="dashboardRecentOrders">
          {orders === null && !error ? <Loading /> : null}
          {Array.isArray(orders) && orders.length === 0 ? (
            <EmptyState>{t('restaurant.empty.no_orders')}</EmptyState>
          ) : null}
          {Array.isArray(orders) && orders.length > 0 ? orders.slice(0, 5).map((o) => orderRow(o, t)) : null}
        </div>
      </div>
    </>
  );
}

export default function RestaurantDashboardPage() {
  return (
    <RequireRole roles={[(u) => u.user_type === 'restaurant_user' && u.role === 'PRIMARY_USER']}>
      <DashboardLayout
        brandKey="restaurant.sidebar_brand"
        nav={RESTAURANT_NAV}
        activeId="dashboard"
        titleKey="restaurant.page.dashboard"
      >
        <RestaurantDashboardHome />
      </DashboardLayout>
    </RequireRole>
  );
}
