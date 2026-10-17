/**
 * src/pages/admin/AdminRestaurantDeletePage.jsx
 * ---------------------------------------------------------------------------
 * Delete/Archive Restaurant — migrated from the delete modal in
 * admin/restaurant/restaurant-details.js. Requires typing DELETE to confirm.
 */
import { useState, useEffect } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import { API } from '../../api/endpoints.js';
import { useI18n } from '../../context/I18nContext.jsx';

export default function AdminRestaurantDeletePage() {
  const { id } = useParams();
  const restaurantId = Number(id);
  const { t, biz } = useI18n();
  const navigate = useNavigate();
  const [confirmText, setConfirmText] = useState('');
  const [status, setStatus] = useState('');
  const [deleteOk, setDeleteOk] = useState(false);
  const [busy, setBusy] = useState(false);
  const [restaurantName, setRestaurantName] = useState('');

  useEffect(() => {
    (async () => {
      try { const d = await API.adminRestaurantDetails(restaurantId); setRestaurantName(biz(d.restaurant, 'restaurant_name')); } catch {}
    })();
  }, [restaurantId, biz]);

  const handleDelete = async () => {
    if (confirmText.trim() !== 'DELETE') return;
    setBusy(true); setStatus(''); setDeleteOk(false);
    try {
      await API.adminDeleteRestaurant(restaurantId);
      setStatus(t('react.deleted_success')); setDeleteOk(true);
      setTimeout(() => navigate('/admin/restaurants'), 1200);
    } catch (e) {
      setBusy(false);
      setStatus(e.message || t('shared.error'));
    }
  };

  return (
    <>
      <div className="page-title-row">
        <h1>{t('admin.btn.delete')}: {restaurantName || `#${restaurantId}`}</h1>
        <Link className="btn btn-ghost btn-sm" to={`/admin/restaurants/${restaurantId}`}>← {t('shared.back')}</Link>
      </div>
      <div className="admin-section">
        <h2>{t('admin.msg.delete_warning')}</h2>
        <p style={{ marginBottom: 16 }}>
          {t('admin.msg.delete_permanent')} <strong>{restaurantName || `#${restaurantId}`}</strong>. {t('admin.msg.delete_archive_hint')} {t('admin.msg.delete_undo')}
        </p>
        <p style={{ marginBottom: 8 }}>{t('admin.msg.type_delete')}</p>
        <input type="text" placeholder={t('admin.btn.confirm_delete')} value={confirmText} onChange={(e) => setConfirmText(e.target.value)} style={{ marginBottom: 16, maxWidth: 320 }} />
        <div className="form-actions">
          <button type="button" className="btn btn-danger" disabled={busy || confirmText.trim() !== 'DELETE'} onClick={handleDelete}>
            {busy ? t('shared.loading') : t('admin.btn.delete_archive')}
          </button>
          <Link to={`/admin/restaurants/${restaurantId}`} className="btn btn-ghost">{t('shared.cancel')}</Link>
        </div>
        {status ? <div className={deleteOk ? 'success-box' : 'error-box'} style={{ marginTop: 12 }}>{status}</div> : null}
      </div>
    </>
  );
}
