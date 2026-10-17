/**
 * src/pages/admin/AdminRestaurantHistoryPage.jsx
 * ---------------------------------------------------------------------------
 * Restaurant History (archived/deleted) — migrated from
 * admin/restaurant/restaurants-history.js.
 */
import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Loading, ErrorBox, EmptyState } from '../../components/states.jsx';
import { API } from '../../api/endpoints.js';
import { useI18n } from '../../context/I18nContext.jsx';

function fmtDate(iso) {
  if (!iso) return '—';
  try { return new Date(iso).toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric' }); }
  catch { return iso; }
}

export default function AdminRestaurantHistoryPage() {
  const { t, biz } = useI18n();
  const [restaurants, setRestaurants] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    (async () => {
      try {
        const data = await API.adminRestaurantHistory();
        setRestaurants((data && data.restaurants) || []);
      } catch (e) {
        setError(e.message || 'Failed to load history.');
        setRestaurants([]);
      }
    })();
  }, []);

  return (
    <>
      <div className="page-title-row">
        <h1>{t('admin.page.history')}</h1>
        <Link className="btn btn-ghost btn-sm" to="/admin/restaurants">← {t('admin.btn.back_restaurants')}</Link>
      </div>
      <div className="admin-section">
        <h2>{t('admin.msg.archived_restaurants')}</h2>
        <p className="text-muted" style={{ marginBottom: 12 }}>{t('admin.msg.archived_hint')}</p>
        {error ? <ErrorBox>{error}</ErrorBox> : null}
        {!restaurants && !error ? <Loading /> : null}
        {restaurants && restaurants.length === 0 && !error ? <EmptyState><p>{t('admin.empty.no_archived')}</p></EmptyState> : null}
        {restaurants && restaurants.length > 0 ? (
          <div className="admin-table-wrap">
            <table className="admin-table">
              <thead><tr>
                <th>{t('admin.table.restaurant')}</th><th>{t('admin.table.id')}</th>
                <th>{t('admin.table.status')}</th><th>{t('admin.table.deleted_at')}</th>
                <th>{t('admin.table.deleted_by')}</th><th>{t('shared.actions')}</th>
              </tr></thead>
              <tbody>
                {restaurants.map((r) => (
                  <tr key={r.restaurant_id}>
                    <td><strong>{biz(r, 'restaurant_name')}</strong></td>
                    <td>{r.restaurant_id}</td>
                    <td><span className="status-pill archived">ARCHIVED</span></td>
                    <td>{fmtDate(r.deleted_at)}</td>
                    <td>{r.deleted_by || '—'}</td>
                    <td><Link className="btn btn-ghost btn-sm" to={`/admin/history/${r.restaurant_id}`}>{t('admin.btn.details')}</Link></td>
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
