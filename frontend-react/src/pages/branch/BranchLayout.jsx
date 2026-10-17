/**
 * src/pages/branch/BranchLayout.jsx
 * ---------------------------------------------------------------------------
 * BRANCH_USER dashboard: persistent SPA shell + home section.
 * React port of branch-dashboard/branch-dashboard.html + branch-dashboard.js.
 * Home shows the three order summary cards (branch-scoped counts) + recent
 * orders for the user's OWN branch only (backend also enforces this).
 * Guard: BRANCH_USER only — <RequireRole> in App.jsx + backend decorators.
 */
import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import DashboardLayout, { formatDateLong } from '../../components/DashboardLayout.jsx';
import { Loading, ErrorBox, EmptyState } from '../../components/states.jsx';
import { API } from '../../api/endpoints.js';
import { useAuth } from '../../context/AuthContext.jsx';
import { useI18n } from '../../context/I18nContext.jsx';
import { IN_PROGRESS_STATUSES, formatOrderDateTime, resourceLabelFor } from '../../components/OrderCard.jsx';

export const BRANCH_NAV = [
  { id: 'branch-dashboard', labelKey: 'branch.nav.dashboard', icon: '📊', to: '/branch', end: true },
  { id: 'new-orders', labelKey: 'shared.new_orders', icon: '🔴', to: '/branch/orders/new' },
  { id: 'in-progress-orders', labelKey: 'shared.in_progress', icon: '🟡', to: '/branch/orders/in-progress' },
  { id: 'completed-orders', labelKey: 'shared.completed', icon: '🟢', to: '/branch/orders/completed' },
  { id: 'availability', labelKey: 'shared.branch_availability', icon: '📅', to: '/branch/availability' },
  { id: 'tables', labelKey: 'shared.tables', icon: '🍽️', to: '/branch/tables' },
  { id: 'menu-preview', labelKey: 'shared.view_customer_menu', icon: '👁️', to: '/branch/menu-preview' },
  { id: 'user-info', labelKey: 'shared.user_info', icon: '🔐', to: '/branch/account' }
];

export default function BranchLayout() {
  return (
    <DashboardLayout brandKey="branch.sidebar_brand" nav={BRANCH_NAV} />
  );
}

/* ------------------------------ Home section ----------------------------- */

export function BranchHome() {
  const { user } = useAuth();
  const { t, language } = useI18n();
  const restaurantId = user?.restaurant_id;
  const branchId = user?.branch_id;

  const [orders, setOrders] = useState(null);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    if (!restaurantId) return;
    try {
      const res = await API.restaurantOrders(restaurantId);
      // Branch-scoped ONLY: never show orders from other branches.
      const all = (res.orders || []).filter((o) => o.branch_id === branchId);
      const sorted = [...all].sort((a, b) => {
        const ta = a.requested_at ? new Date(a.requested_at).getTime() : 0;
        const tb = b.requested_at ? new Date(b.requested_at).getTime() : 0;
        return tb - ta || (b.id || 0) - (a.id || 0);
      });
      setOrders(sorted);
      setError('');
    } catch (e) {
      setError(e.message || 'Failed to load recent orders.');
      setOrders([]);
    }
  }, [restaurantId, branchId]);

  useEffect(() => { load(); }, [load]);

  const sorted = orders || [];
  const newCount = sorted.filter((o) => o.status === 'PENDING').length;
  const inProgressCount = sorted.filter((o) => IN_PROGRESS_STATUSES.includes(o.status)).length;
  const completedCount = sorted.filter((o) => o.status === 'COMPLETED').length;
  const recent = sorted.slice(0, 10);

  const sectionFor = (status) => (
    status === 'COMPLETED' ? '/branch/orders/completed'
      : IN_PROGRESS_STATUSES.includes(status) ? '/branch/orders/in-progress'
        : '/branch/orders/new'
  );

  return (
    <>
      <div className="page-title-row">
        <h1>{t('branch.section.dashboard')}</h1>
        <span className="page-date">{formatDateLong()}</span>
      </div>

      <div className="orders-summary-grid">
        <Link className="summary-card card-red" to="/branch/orders/new">
          <span className="indicator-dot dot-red" />
          <div className="summary-card-info">
            <span className="summary-card-label">{t('branch.section.new_orders')}</span>
            <span className="summary-card-count">{newCount}</span>
          </div>
        </Link>
        <Link className="summary-card card-yellow" to="/branch/orders/in-progress">
          <span className="indicator-dot dot-yellow" />
          <div className="summary-card-info">
            <span className="summary-card-label">{t('branch.section.in_progress')}</span>
            <span className="summary-card-count">{inProgressCount}</span>
          </div>
        </Link>
        <Link className="summary-card card-green" to="/branch/orders/completed">
          <span className="indicator-dot dot-green" />
          <div className="summary-card-info">
            <span className="summary-card-label">{t('branch.section.completed')}</span>
            <span className="summary-card-count">{completedCount}</span>
          </div>
        </Link>
      </div>

      <div className="admin-section">
        <h2>{t('branch.section.recent_orders')}</h2>
        <div>
          {orders === null && !error ? <Loading /> : null}
          {error ? <ErrorBox>{error}</ErrorBox> : null}
          {Array.isArray(orders) && !recent.length ? (
            <EmptyState>{t('react.no_recent_orders')}</EmptyState>
          ) : null}
          {recent.map((order) => (
            <Link key={order.id} className="order-row clickable" to={sectionFor(order.status)}>
              <div className="order-main">
                <strong className="order-id">#{order.order_number || order.id}</strong>
                <span className={`status-pill ${order.status}`}>
                  {order.status === 'PENDING' ? t('shared.pending')
                    : order.status === 'ACCEPTED' ? t('shared.accepted')
                      : order.status === 'PREPARING' ? t('shared.preparing')
                        : order.status === 'READY' ? t('shared.ready')
                          : order.status === 'COMPLETED' ? t('shared.completed')
                            : t('shared.cancelled')}
                </span>
              </div>
              <div className="order-details-inline">
                <span>{t('shared.table_chair')}: {resourceLabelFor(order)}</span>
                <span>{t('shared.grand_total')}: {Number(order.total_after_vat).toFixed(2)} {t('shared.egp')}</span>
                <span>{formatOrderDateTime(order.requested_at, language)}</span>
              </div>
            </Link>
          ))}
        </div>
      </div>
    </>
  );
}

