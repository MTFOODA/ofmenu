/**
 * src/pages/admin/AdminAdminsPage.jsx
 * ---------------------------------------------------------------------------
 * Admin Management (list) — migrated from admin/add-admin/admins.js.
 */
import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Loading, ErrorBox, EmptyState } from '../../components/states.jsx';
import { API } from '../../api/endpoints.js';
import { useI18n } from '../../context/I18nContext.jsx';
import { StatusBadge } from '../../components/ui.jsx';

export default function AdminAdminsPage() {
  const { t } = useI18n();
  const [admins, setAdmins] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    (async () => {
      try {
        const data = await API.listAdmins();
        setAdmins((data && data.admins) || []);
      } catch (e) {
        setError(e.message || 'Failed to load administrators.');
        setAdmins([]);
      }
    })();
  }, []);

  return (
    <>
      <div className="page-title-row">
        <h1>{t('admin.page.admins')}</h1>
        <Link className="btn btn-primary" to="/admin/admins/add">{t('admin.btn.add_admin')}</Link>
      </div>
      <div className="admin-section">
        <h2>{t('admin.section.all_admins')}</h2>
        {error ? <ErrorBox>{error}</ErrorBox> : null}
        {!admins && !error ? <Loading /> : null}
        {admins && admins.length === 0 && !error ? <EmptyState><p>{t('admin.empty.no_admins')}</p></EmptyState> : null}
        {admins && admins.length > 0 ? (
          <div className="admin-table-wrap">
            <table className="admin-table">
              <thead><tr>
                <th>{t('shared.username')}</th><th>{t('shared.date')}</th>
                <th>{t('admin.table.created_by')}</th><th>{t('shared.status')}</th>
              </tr></thead>
              <tbody>
                {admins.map((a) => (
                  <tr key={a.id}>
                    <td><strong>{a.username}</strong></td>
                    <td>{a.created_at ? a.created_at.slice(0, 10) : '—'}</td>
                    <td>{a.created_by || 'system'}</td>
                    <td><StatusBadge status={String(a.status || 'ACTIVE').toUpperCase()} /></td>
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
