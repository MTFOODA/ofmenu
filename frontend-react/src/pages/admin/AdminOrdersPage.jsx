/**
 * src/pages/admin/AdminOrdersPage.jsx
 * ---------------------------------------------------------------------------
 * Admin Orders — migrated from admin/restaurant/orders.js.
 * Lists all customer orders across all restaurants.
 */
import { useEffect, useState } from 'react';
import { Loading, ErrorBox, EmptyState } from '../../components/states.jsx';
import { API } from '../../api/endpoints.js';
import { useI18n } from '../../context/I18nContext.jsx';
import { StatusBadge } from '../../components/ui.jsx';

function fmtDate(iso) {
  if (!iso) return '—';
  try { return new Date(iso).toLocaleString(undefined, { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' }); }
  catch { return iso; }
}

export default function AdminOrdersPage() {
  const { t } = useI18n();
  const [orders, setOrders] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    (async () => {
      try {
        const data = await API.adminListOrders();
        setOrders((data && data.orders) || []);
      } catch (e) {
        setError(e.message || 'Failed to load orders.');
        setOrders([]);
      }
    })();
  }, []);

  return (
    <>
      <div className="page-title-row"><h1>{t('admin.page.orders')}</h1></div>
      <div className="admin-section">
        <h2>{t('admin.section.all_orders')}</h2>
        {error ? <ErrorBox>{error}</ErrorBox> : null}
        {!orders && !error ? <Loading /> : null}
        {orders && orders.length === 0 && !error ? <EmptyState><p>{t('admin.empty.no_orders')}</p></EmptyState> : null}
        {orders && orders.length > 0 ? (
          <div className="admin-table-wrap">
            <table className="admin-table">
              <thead><tr>
                <th>{t('admin.table.order_num')}</th><th>{t('admin.table.restaurant_id')}</th>
                <th>{t('admin.table.branch_id')}</th><th>{t('admin.table.table')}</th>
                <th>{t('admin.table.total')}</th><th>{t('shared.status')}</th><th>{t('shared.date')}</th>
              </tr></thead>
              <tbody>
                {orders.map((o) => (
                  <tr key={o.id}>
                    <td><strong>#{o.order_number}</strong></td>
                    <td>{o.restaurant_id}</td>
                    <td>{o.branch_id}</td>
                    <td>{o.table_number}</td>
                    <td>{Number(o.total_after_vat).toFixed(2)} {t('shared.egp')}</td>
                    <td><StatusBadge status={o.status} /></td>
                    <td>{fmtDate(o.requested_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : null}
      </div>
    </>
  );
}
