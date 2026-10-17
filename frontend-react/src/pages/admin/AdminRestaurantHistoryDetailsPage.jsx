/**
 * src/pages/admin/AdminRestaurantHistoryDetailsPage.jsx
 * ---------------------------------------------------------------------------
 * Archived Restaurant Details — read-only view of archived data.
 */
import { useEffect, useState } from 'react';
import { useParams, Link } from 'react-router-dom';
import { API } from '../../api/endpoints.js';
import { useI18n } from '../../context/I18nContext.jsx';
import { Loading, ErrorBox, EmptyState } from '../../components/states.jsx';
import { StatusBadge } from '../../components/ui.jsx';

function fmtDate(iso) {
  if (!iso) return '—';
  try { return new Date(iso).toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric' }); }
  catch { return iso; }
}

export default function AdminRestaurantHistoryDetailsPage() {
  const { id } = useParams();
  const restaurantId = Number(id);
  const { t, biz } = useI18n();
  const [detail, setDetail] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    (async () => {
      try {
        const data = await API.adminRestaurantHistoryDetails(restaurantId);
        setDetail(data);
      } catch (e) { setError(e.message || 'Failed to load archived restaurant details.'); }
    })();
  }, [restaurantId]);

  if (error) return (<><div className="page-title-row"><h1>{t('admin.page.history_details')}</h1><Link className="btn btn-ghost btn-sm" to="/admin/history">← {t('admin.btn.back_history')}</Link></div><ErrorBox>{error}</ErrorBox></>);
  if (!detail) return <Loading />;

  const users = detail.users || [];
  const branches = detail.branches || [];
  const categories = detail.categories || [];
  const items = detail.items || [];
  const info = detail.info || {};
  const vat = detail.vat || {};

  return (
    <>
      <div className="page-title-row">
        <h1>{t('admin.page.history_details')}: {biz(detail, 'restaurant_name')}</h1>
        <span className="status-pill archived" style={{ fontWeight: 700 }}>{t('admin.status.archived')}</span>
        <Link className="btn btn-ghost btn-sm" to="/admin/history">← {t('admin.btn.back_history')}</Link>
      </div>
      <div className="detail-grid">
        <div className="detail-box"><div className="detail-label">{t('admin.table.id')}</div><div className="detail-value">#{detail.id}</div></div>
        <div className="detail-box"><div className="detail-label">{t('admin.table.users')}</div><div className="detail-value">{users.length}</div></div>
        <div className="detail-box"><div className="detail-label">{t('admin.table.branches')}</div><div className="detail-value">{branches.length}</div></div>
        <div className="detail-box"><div className="detail-label">{t('admin.table.categories')}</div><div className="detail-value">{categories.length}</div></div>
        <div className="detail-box"><div className="detail-label">{t('admin.table.items')}</div><div className="detail-value">{items.length}</div></div>
        <div className="detail-box"><div className="detail-label">{t('restaurant.label.vat')}</div><div className="detail-value">{vat.vat_percentage || '—'}</div></div>
      </div>
      <div className="admin-section">
        <h2>{t('admin.section.archived_info')}</h2>
        <div className="admin-list">
          <div className="admin-row"><strong>{t('admin.table.id')}:</strong><span>{detail.id}</span></div>
          <div className="admin-row"><strong>{t('shared.name')}:</strong><span>{biz(detail, 'restaurant_name')}</span></div>
          <div className="admin-row"><strong>{t('shared.status')}:</strong><span className="status-pill archived">ARCHIVED</span></div>
          <div className="admin-row"><strong>{t('admin.table.deleted_at')}:</strong><span>{fmtDate(detail.deleted_at)}</span></div>
          <div className="admin-row"><strong>{t('admin.table.deleted_by')}:</strong><span>{detail.deleted_by || '—'}</span></div>
          <div className="admin-row"><strong>{t('shared.date')}:</strong><span>{fmtDate(detail.created_at)}</span></div>
          <div className="admin-row"><strong>{t('restaurant.label.address')}:</strong><span>{info.address || '—'}</span></div>
          <div className="admin-row"><strong>{t('restaurant.label.phone')}:</strong><span>{info.phone || '—'}</span></div>
        </div>
      </div>
      <div className="admin-section"><h2>{t('admin.table.users')} ({users.length})</h2>
        {users.length === 0 ? <EmptyState /> : (<div className="admin-table-wrap"><table className="admin-table"><thead><tr><th>{t('admin.table.id')}</th><th>{t('shared.username')}</th><th>{t('admin.table.role')}</th><th>{t('shared.status')}</th></tr></thead><tbody>{users.map((u) => <tr key={u.user_id}><td>{u.user_id}</td><td>{u.username}</td><td><StatusBadge status={u.role} /></td><td><StatusBadge status={String(u.status || '').toUpperCase()} /></td></tr>)}</tbody></table></div>)}
      </div>
      <div className="admin-section"><h2>{t('admin.table.branches')} ({branches.length})</h2>
        {branches.length === 0 ? <EmptyState /> : (<div className="admin-table-wrap"><table className="admin-table"><thead><tr><th>ID</th><th>{t('shared.name')}</th><th>{t('react.th.code')}</th><th>{t('shared.status')}</th></tr></thead><tbody>{branches.map((b) => <tr key={b.branch_id}><td>{b.branch_id}</td><td>{biz(b, 'branch_name')}</td><td>{b.branch_code || ''}</td><td><StatusBadge status={b.status} /></td></tr>)}</tbody></table></div>)}
      </div>
    </>
  );
}
