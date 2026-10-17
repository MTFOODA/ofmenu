/**
 * src/pages/admin/AdminCustomersPage.jsx
 * ---------------------------------------------------------------------------
 * Admin Customers — migrated from admin/customers/customers.js.
 * Lists customers with their order counts and restaurants.
 *
 * Reused for the Restaurant User panel via the `restaurantScoped` prop:
 * when set, data comes from GET /restaurants/:id/customers which the backend
 * scopes server-side to the logged-in restaurant user's own restaurant.
 */
import { useEffect, useState } from 'react';
import { Loading, ErrorBox, EmptyState } from '../../components/states.jsx';
import { API } from '../../api/endpoints.js';
import { useAuth } from '../../context/AuthContext.jsx';
import { useI18n } from '../../context/I18nContext.jsx';

function fmtDate(iso) {
  if (!iso) return '—';
  try { return new Date(iso).toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric' }); }
  catch { return iso; }
}

export default function AdminCustomersPage({ restaurantScoped = false }) {
  const { t } = useI18n();
  const { user } = useAuth();
  const [customers, setCustomers] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    if (restaurantScoped && !user?.restaurant_id) return undefined;
    let alive = true;
    (async () => {
      try {
        const data = restaurantScoped
          ? await API.restaurantCustomers(user.restaurant_id)
          : await API.adminCustomers();
        if (alive) setCustomers((data && data.customers) || []);
      } catch (e) {
        if (alive) {
          setError(e.message || 'Failed to load customers.');
          setCustomers([]);
        }
      }
    })();
    return () => { alive = false; };
  }, [restaurantScoped, user]);

  return (
    <>
      <div className="page-title-row"><h1>{t('admin.page.customers')}</h1></div>
      <div className="admin-section">
        <h2>{t(restaurantScoped ? 'restaurant.section.my_customers' : 'admin.section.all_customers')}</h2>
        {error ? <ErrorBox>{error}</ErrorBox> : null}
        {!customers && !error ? <Loading /> : null}
        {customers && customers.length === 0 && !error ? <EmptyState><p>{t('admin.empty.no_customers')}</p></EmptyState> : null}
        {customers && customers.length > 0 ? (
          <div className="admin-table-wrap">
            <table className="admin-table">
              <thead><tr>
                <th>{t('shared.name')}</th><th>{t('shared.username')}</th>
                <th>{t('shared.email')}</th><th>{t('shared.phone')}</th>
                <th>{t('admin.table.orders')}</th><th>{t('admin.table.restaurant')}</th>
                <th>{t('shared.date')}</th>
              </tr></thead>
              <tbody>
                {customers.map((c, i) => {
                  const restaurants = (c.restaurants || []).join(', ') || '—';
                  return (
                    <tr key={c.id || i}>
                      <td><strong>{c.name || '—'}</strong></td>
                      <td>{c.username || '—'}</td>
                      <td>{c.email || '—'}</td>
                      <td>{c.phone || '—'}</td>
                      <td><span className={`status-pill ${c.order_count > 0 ? 'active' : ''}`}>{c.order_count}</span></td>
                      <td>{restaurants}</td>
                      <td>{fmtDate(c.created_at)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : null}
      </div>
    </>
  );
}
