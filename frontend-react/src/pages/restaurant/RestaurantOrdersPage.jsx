/**
 * src/pages/restaurant/RestaurantOrdersPage.jsx
 * ---------------------------------------------------------------------------
 * React port of orders/orders.html + orders.js (combined view: all statuses
 * on one screen, PRIMARY_USER). Preserves:
 *  • Section split: PENDING / ACCEPTED+PREPARING+READY / COMPLETED
 *  • Count badges + summary badges
 *  • Live refresh every 8 seconds (same interval as legacy; paused when the
 *    tab is hidden so it never overloads the API)
 *  • Pending-count badge from GET /orders/pending-count/<id>
 * Status transitions live in the shared OrderCard component (real endpoints).
 */
import { useCallback, useEffect, useState } from 'react';
import { API } from '../../api/endpoints.js';
import { useAuth } from '../../context/AuthContext.jsx';
import { useI18n } from '../../context/I18nContext.jsx';
import OrderCard, { IN_PROGRESS_STATUSES } from '../../components/OrderCard.jsx';
import { usePolling } from '../../hooks/usePolling.js';
import { Loading, ErrorBox, EmptyState } from '../../components/states.jsx';

const POLL_MS = 8000; // legacy behaviour

export default function RestaurantOrdersPage() {
  const { user } = useAuth();
  const { t } = useI18n();
  const restaurantId = user?.restaurant_id;

  const [orders, setOrders] = useState(null);
  const [pendingCount, setPendingCount] = useState(0);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    if (!restaurantId) return;
    try {
      const res = await API.restaurantOrders(restaurantId);
      setOrders(res.orders || []);
      setError('');
    } catch (e) {
      setError(e.message || t('shared.failed_load_orders'));
      setOrders([]);
    }
    try {
      const res = await API.pendingOrderCount(restaurantId);
      setPendingCount(res.pending_count || 0);
    } catch {
      // Ignore badge errors (same as legacy updatePendingBadge)
    }
  }, [restaurantId, t]);

  useEffect(() => { load(); }, [load]);
  usePolling(load, POLL_MS, !!restaurantId);

  const all = orders || [];
  const newOrders = all.filter((o) => o.status === 'PENDING');
  const inProgress = all.filter((o) => IN_PROGRESS_STATUSES.includes(o.status));
  const completed = all.filter((o) => o.status === 'COMPLETED');

  const section = (title, list, emptyKey) => (
    <section className="orders-section">
      <div className="orders-section-header">
        <h2>{t(title)}</h2>
        <span className="count-badge">{list.length}</span>
      </div>
      <div className="order-list">
        {list.map((o) => <OrderCard key={o.id} order={o} onChanged={load} />)}
        {!list.length ? <EmptyState>{t(emptyKey)}</EmptyState> : null}
      </div>
    </section>
  );

  return (
    <>
      <div className="page-header">
        <h1>{t('shared.orders')}</h1>
        <span className="count-badge count-red">{t('react.orders_title')} {pendingCount > 0 ? `🔴 ${pendingCount}` : ''}</span>
      </div>

      {orders === null && !error ? <Loading /> : null}
      {error ? <ErrorBox>{error}</ErrorBox> : null}

      <div className="orders-container">
        <div className="orders-summary" aria-label={t('react.orders_title')}>
          <div className="summary-item">
            <span className="summary-label">{t('shared.new_orders')}</span>
            <span className="count-badge count-red">{newOrders.length}</span>
          </div>
          <div className="summary-item">
            <span className="summary-label">{t('shared.in_progress')}</span>
            <span className="count-badge count-yellow">{inProgress.length}</span>
          </div>
        </div>

        <div className="orders-sections">
          {section('shared.new_orders', newOrders, 'shared.empty_new_orders')}
          {section('shared.in_progress', inProgress, 'shared.empty_in_progress')}
        </div>
      </div>

      <div className="orders-container completed-container">
        <div className="orders-section-header completed-header">
          <h2>{t('shared.completed')}</h2>
          <span className="count-badge count-green">{completed.length}</span>
        </div>
        <div className="order-list">
          {completed.map((o) => <OrderCard key={o.id} order={o} onChanged={load} />)}
          {!completed.length ? <EmptyState>{t('shared.empty_completed')}</EmptyState> : null}
        </div>
      </div>
    </>
  );
}
