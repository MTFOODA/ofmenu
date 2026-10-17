/**
 * src/pages/restaurant/RestaurantLayout.jsx
 * ---------------------------------------------------------------------------
 * PRIMARY_USER dashboard: persistent header/sidebar SPA shell + home section.
 * React port of dashboard/dashboard.html + dashboard.js + restaurant-shell.js.
 * All sidebar sections are internal React Router routes (no page reloads).
 * Guard: PRIMARY_USER only — BRANCH_USER/anonymous users are bounced by
 * <RequireRole> in App.jsx, and the backend decorators enforce it too.
 */
import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import DashboardLayout from '../../components/DashboardLayout.jsx';
import { Loading, ErrorBox, EmptyState } from '../../components/states.jsx';
import { API } from '../../api/endpoints.js';
import { useAuth } from '../../context/AuthContext.jsx';
import { useI18n } from '../../context/I18nContext.jsx';
import { formatDateLong } from '../../components/DashboardLayout.jsx';
import { StatusBadge } from '../../components/ui.jsx';

export const RESTAURANT_NAV = [
  { id: 'dashboard', labelKey: 'restaurant.nav.dashboard', icon: '📊', to: '/restaurant', end: true },
  { id: 'menu', labelKey: 'shared.manage_menu', icon: '📋', to: '/restaurant/menu' },
  { id: 'branches', labelKey: 'shared.branches', icon: '🏬', to: '/restaurant/branches' },
  { id: 'restaurant-users', labelKey: 'shared.restaurant_users', icon: '👥', to: '/restaurant/users' },
  { id: 'branch-users', labelKey: 'shared.branch_users', icon: '🧑‍💼', to: '/restaurant/branch-users' },
  { id: 'customers', labelKey: 'restaurant.nav.customers', icon: '🧑‍🦱', to: '/restaurant/customers' },
  { id: 'user-info', labelKey: 'shared.user_info', icon: '🔐', to: '/restaurant/account' },
  { id: 'restaurant-info', labelKey: 'shared.restaurant_info', icon: 'ℹ️', to: '/restaurant/info' },
  { id: 'orders', labelKey: 'shared.orders', icon: '📦', to: '/restaurant/orders' }
];

export default function RestaurantLayout() {
  return (
    <DashboardLayout brandKey="restaurant.sidebar_brand" nav={RESTAURANT_NAV} />
  );
}

/* ------------------------------ Home section ----------------------------- */

export function RestaurantHome() {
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

  const cards = stats ? [
    { label: t('shared.restaurant_users'), value: stats.restaurant_users || 0, icon: '👥', to: '/restaurant/users' },
    { label: t('shared.branch_users'), value: stats.branch_users || 0, icon: '🧑‍💼', to: '/restaurant/branch-users' },
    { label: t('restaurant.section.categories'), value: stats.categories || 0, icon: '📂', to: '/restaurant/menu' },
    { label: t('restaurant.section.items'), value: stats.items || 0, icon: '🍽', to: '/restaurant/menu' },
    { label: t('shared.orders'), value: stats.orders || 0, icon: '📦', to: '/restaurant/orders' }
  ] : null;

  const recent = Array.isArray(orders) ? orders.slice(0, 5) : [];

  return (
    <>
      <div className="page-title-row">
        <h1>{t('restaurant.page.dashboard')}</h1>
        <span className="page-date">{formatDateLong()}</span>
      </div>

      {/* Statistics cards */}
      <div className="stats-grid">
        {!stats && !error ? <Loading /> : null}
        {error ? <ErrorBox>{error}</ErrorBox> : null}
        {cards ? cards.map((c) => (
          <Link key={c.label} to={c.to} className="stat-card" role="button">
            <span className="stat-icon" aria-hidden="true">{c.icon}</span>
            <span className="stat-label">{c.label}</span>
            <span className="stat-value">{c.value}</span>
          </Link>
        )) : null}
      </div>

      {/* Recent Orders */}
      <div className="admin-section">
        <h2>{t('shared.recent_orders')}</h2>
        <div>
          {orders === null ? <Loading /> : null}
          {orders && orders.error ? <ErrorBox>{orders.error}</ErrorBox> : null}
          {Array.isArray(orders) && orders.length === 0 ? (
            <EmptyState>{t('restaurant.empty.no_orders')}</EmptyState>
          ) : null}
          {recent.map((o) => (
            <Link key={o.id} className="admin-row clickable" to="/restaurant/orders">
              <strong>{o.order_number || `${t('shared.order_num')}${o.id}`}</strong>
              <StatusBadge status={o.status} />
              <span>{o.customer_name || t('shared.customer')}</span>
              <span className="text-muted">{t('shared.table_chair')} {o.table_number || '—'}</span>
              <span className="text-muted">
                {o.created_at || o.requested_at ? new Date(o.created_at || o.requested_at).toLocaleDateString() : ''}
              </span>
            </Link>
          ))}
        </div>
      </div>
    </>
  );
}
