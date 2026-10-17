/**
 * src/pages/admin/AdminRestaurantDetailsPage.jsx
 * ---------------------------------------------------------------------------
 * Restaurant Details — migrated from admin/restaurant/restaurant-details.js.
 * Shows restaurant overview + users/branches/categories/items/orders.
 * Supports adding restaurant users and archiving the restaurant.
 */
import { useEffect, useState, useCallback } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import { API } from '../../api/endpoints.js';
import { useI18n } from '../../context/I18nContext.jsx';
import { Loading, ErrorBox, EmptyState, SuccessBox } from '../../components/states.jsx';
import { StatusBadge } from '../../components/ui.jsx';

function fmtDate(iso) {
  if (!iso) return '—';
  try { return new Date(iso).toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric' }); }
  catch { return iso; }
}

export default function AdminRestaurantDetailsPage() {
  const { id } = useParams();
  const restaurantId = Number(id);
  // `biz` resolves the bilingual DB columns (restaurant_name_ar / _en) for the
  // account language; it is required by the Restaurant info row below.
  const { t, biz } = useI18n();
  const navigate = useNavigate();
  const [detail, setDetail] = useState(null);
  const [loadError, setLoadError] = useState('');

  const loadDetails = useCallback(async () => {
    try {
      const data = await API.adminRestaurantDetails(restaurantId);
      setDetail(data);
    } catch (e) {
      setLoadError(e.message || t('shared.error'));
    }
  }, [restaurantId]);

  useEffect(() => { loadDetails(); }, [loadDetails]);

  if (loadError) return (
    <>
      <div className="page-title-row">
        <h1>{t('admin.page.restaurant_details')}</h1>
        <Link className="btn btn-ghost btn-sm" to="/admin/restaurants">← {t('admin.btn.back_restaurants')}</Link>
      </div>
      <ErrorBox>{loadError}</ErrorBox>
    </>
  );

  if (!detail) return <Loading />;

  const r = detail.restaurant;
  const info = detail.info || {};
  const stats = detail.stats || {};
  const detailUsers = detail.users || [];

  return (
    <>
      <div className="page-title-row">
        <h1>{t('admin.page.restaurant_details')}: {r.restaurant_name}</h1>
        <Link className="btn btn-primary" to={`/admin/restaurants/${restaurantId}/add-user`}>{t('admin.btn.add_user')}</Link>
        <Link className="btn btn-danger" to={`/admin/restaurants/${restaurantId}/delete`}>{t('admin.btn.delete')}</Link>
        <Link className="btn btn-ghost btn-sm" to="/admin/restaurants">← {t('admin.btn.back_restaurants')}</Link>
      </div>
      <div className="detail-grid">
        <div className="detail-box"><div className="detail-label">{t('admin.table.id')}</div><div className="detail-value">#{r.id}</div></div>
        <div className="detail-box"><div className="detail-label">{t('admin.table.users')}</div><div className="detail-value">{stats.users || 0}</div></div>
        <div className="detail-box"><div className="detail-label">{t('admin.table.branches')}</div><div className="detail-value">{stats.branches || 0}</div></div>
        <div className="detail-box"><div className="detail-label">{t('admin.table.categories')}</div><div className="detail-value">{stats.categories || 0}</div></div>
        <div className="detail-box"><div className="detail-label">{t('admin.table.items')}</div><div className="detail-value">{stats.items || 0}</div></div>
        <div className="detail-box"><div className="detail-label">{t('admin.table.orders')}</div><div className="detail-value">{stats.orders || 0}</div></div>
        <div className="detail-box"><div className="detail-label">{t('restaurant.label.vat')}</div><div className="detail-value">{Number(detail.vat_percentage || 0)}</div></div>
      </div>
      <div className="admin-section">
        <h2>{t('admin.section.restaurant_info')}</h2>
        <div className="admin-list">
          <div className="admin-row"><strong>{t('admin.table.id')}:</strong><span>{r.id}</span></div>
          <div className="admin-row"><strong>{t('restaurant.label.restaurant_name')}:</strong><span>{biz(r, 'restaurant_name')}</span></div>
          <div className="admin-row"><strong>{t('shared.status')}:</strong><StatusBadge status={r.status} /></div>
          <div className="admin-row"><strong>{t('restaurant.label.address')}:</strong><span>{info.address || '—'}</span></div>
          <div className="admin-row"><strong>{t('restaurant.label.phone')}:</strong><span>{info.phone || '—'}</span></div>
          <div className="admin-row"><strong>{t('shared.date')}:</strong><span>{fmtDate(r.created_at)}</span></div>
          <div className="admin-row"><strong>{t('admin.table.created_by')}:</strong><span>{r.created_by}</span></div>
        </div>
      </div>
      <div className="admin-section">
        <h2>{t('admin.table.users')} ({detailUsers.length})</h2>
        {detailUsers.length === 0 ? <EmptyState>{t('react.no_restaurant_users')}</EmptyState> : (
          <div className="admin-table-wrap">
            <table className="admin-table">
              <thead><tr><th>{t('shared.username')}</th><th>{t('admin.table.role')}</th><th>{t('shared.status')}</th><th>{t('shared.date')}</th></tr></thead>
              <tbody>{detailUsers.map((u) => (
                <tr key={u.id}><td><strong>{u.username}</strong></td><td><StatusBadge status={u.role} /></td><td><StatusBadge status={u.status} /></td><td>{fmtDate(u.created_at)}</td></tr>
              ))}</tbody>
            </table>
          </div>
        )}
      </div>
    </>
  );
}
