/**
 * src/pages/branch/BranchOrdersPage.jsx
 * ---------------------------------------------------------------------------
 * React port of the legacy single-status order pages (new-orders.html /
 * in-progress-orders.html / completed-orders.html) mounted inside the Branch
 * Dashboard SPA shell (orders-spa.js mount adapters). Branch-scoped filtering
 * (own branch only), newest first, ?order_id highlight, 8s live refresh —
 * identical behaviour to the legacy mountOrderSection.
 */
import { useCallback, useEffect, useState } from 'react';
import { useParams, useSearchParams } from 'react-router-dom';
import { API } from '../../api/endpoints.js';
import { useAuth } from '../../context/AuthContext.jsx';
import { useI18n } from '../../context/I18nContext.jsx';
import OrderCard, { IN_PROGRESS_STATUSES } from '../../components/OrderCard.jsx';
import { usePolling } from '../../hooks/usePolling.js';
import { Loading, ErrorBox, EmptyState } from '../../components/states.jsx';

const POLL_MS = 8000; // legacy behaviour

const FILTERS = {
  new: {
    include: (o) => o.status === 'PENDING',
    titleKey: 'shared.new_orders',
    emptyKey: 'shared.empty_new_orders'
  },
  'in-progress': {
    include: (o) => IN_PROGRESS_STATUSES.includes(o.status),
    titleKey: 'shared.in_progress',
    emptyKey: 'shared.empty_in_progress'
  },
  completed: {
    include: (o) => o.status === 'COMPLETED',
    titleKey: 'shared.completed',
    emptyKey: 'shared.empty_completed'
  }
};

export default function BranchOrdersPage() {
  const { filter = 'new' } = useParams();
  const [searchParams] = useSearchParams();
  const { user } = useAuth();
  const { t } = useI18n();

  const config = FILTERS[filter] || FILTERS.new;
  const restaurantId = user?.restaurant_id;
  const branchId = user?.branch_id;
  const highlightId = searchParams.get('order_id');

  const [orders, setOrders] = useState(null);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    if (!restaurantId) return;
    try {
      const res = await API.restaurantOrders(restaurantId);
      // Branch-scoped ONLY: never show orders from other branches.
      const all = (res.orders || []).filter((o) => o.branch_id === branchId);
      setOrders(all);
      setError('');
    } catch (e) {
      setError(e.message || t('shared.failed_load_orders'));
      setOrders([]);
    }
  }, [restaurantId, branchId, t]);

  useEffect(() => { load(); }, [load]);
  usePolling(load, POLL_MS, !!restaurantId);

  const all = orders || [];
  // Newest first (requested_at descending), then id as a stable tiebreaker —
  // same sort the legacy pages use.
  const sorted = all.filter(config.include).sort((a, b) => {
    const ta = a.requested_at ? new Date(a.requested_at).getTime() : 0;
    const tb = b.requested_at ? new Date(b.requested_at).getTime() : 0;
    return tb - ta || (b.id || 0) - (a.id || 0);
  });

  // If the highlighted order moved to another status, point at the right tab.
  const highlighted = highlightId ? all.find((o) => String(o.id) === String(highlightId)) : null;

  return (
    <>
      <div className="page-title-row">
        <h1>{t(config.titleKey)}</h1>
        <span className="count-badge">{sorted.length}</span>
      </div>

      {orders === null && !error ? <Loading /> : null}
      {error ? <ErrorBox>{error}</ErrorBox> : null}

      <div className="order-list">
        {sorted.map((o) => (
          <OrderCard
            key={o.id}
            order={o}
            highlight={highlightId && String(o.id) === String(highlightId) && config.include(o)}
            onChanged={load}
          />
        ))}
        {!sorted.length && !error ? <EmptyState>{t(config.emptyKey)}</EmptyState> : null}
      </div>
    </>
  );
}
