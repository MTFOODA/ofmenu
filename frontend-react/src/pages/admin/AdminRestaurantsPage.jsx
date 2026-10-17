/**
 * src/pages/admin/AdminRestaurantsPage.jsx
 * ---------------------------------------------------------------------------
 * Admin Restaurants list — migrated from admin/restaurant/restaurants.js.
 * Lists every restaurant with live PostgreSQL counts. Rows link to details.
 * Includes "Add Restaurant" link. Full CRUD: view, edit, delete via details.
 */
import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Loading, ErrorBox, EmptyState } from '../../components/states.jsx';
import { API } from '../../api/endpoints.js';
import { useI18n } from '../../context/I18nContext.jsx';
import { StatusBadge } from '../../components/ui.jsx';

function fmtDate(iso) {
  if (!iso) return '—';
  try { return new Date(iso).toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric' }); }
  catch { return iso; }
}

export default function AdminRestaurantsPage() {
  const { t, biz } = useI18n();
  const [restaurants, setRestaurants] = useState(null);
  const [error, setError] = useState('');

  const load = async () => {
    try {
      const data = await API.adminListRestaurants();
      setRestaurants((data && data.restaurants) || []);
      setError('');
    } catch (e) {
      setError(e.message || 'Failed to load restaurants.');
      setRestaurants([]);
    }
  };

  useEffect(() => { load(); }, []);

  return (
    <>
      <div className="page-title-row">
        <h1>{t('admin.page.restaurants')}</h1>
        <Link className="btn btn-primary" to="/admin/restaurants/add">
          {t('admin.btn.add_restaurant')}
        </Link>
      </div>
      <div className="admin-section">
        <h2>{t('admin.section.all_restaurants')}</h2>
        {error ? <ErrorBox>{error}</ErrorBox> : null}
        {!restaurants && !error ? <Loading /> : null}
        {restaurants && restaurants.length === 0 && !error ? (
          <EmptyState>
            <p>{t('admin.empty.no_restaurants')}</p>
            <Link className="btn btn-primary" to="/admin/restaurants/add" style={{ marginTop: 8 }}>
              {t('admin.btn.add_restaurant')}
            </Link>
          </EmptyState>
        ) : null}
        {restaurants && restaurants.length > 0 ? (
          <div className="admin-table-wrap">
            <table className="admin-table">
              <thead>
                <tr>
                  <th>{t('admin.table.restaurant')}</th>
                  <th>{t('admin.table.id')}</th>
                  <th>{t('admin.table.primary_user')}</th>
                  <th>{t('admin.table.users')}</th>
                  <th>{t('admin.table.branches')}</th>
                  <th>{t('admin.table.categories')}</th>
                  <th>{t('admin.table.items')}</th>
                  <th>{t('admin.table.orders')}</th>
                  <th>{t('shared.status')}</th>
                  <th>{t('shared.date')}</th>
                  <th>{t('shared.actions')}</th>
                </tr>
              </thead>
              <tbody>
                {restaurants.map((r) => (
                  <tr key={r.id}>
                    <td><strong>{biz(r, 'restaurant_name')}</strong></td>
                    <td>{r.id}</td>
                    <td>{r.primary_username || '—'}</td>
                    <td>{r.user_count}</td>
                    <td>{r.branch_count}</td>
                    <td>{r.category_count}</td>
                    <td>{r.item_count}</td>
                    <td>{r.order_count}</td>
                    <td><StatusBadge status={r.status} /></td>
                    <td>{fmtDate(r.created_at)}</td>
                    <td>
                      <Link className="btn btn-ghost btn-sm" to={`/admin/restaurants/${r.id}`}>
                        {t('admin.btn.details')}
                      </Link>
                    </td>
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
