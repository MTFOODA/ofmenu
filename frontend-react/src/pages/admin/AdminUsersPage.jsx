/**
 * src/pages/admin/AdminUsersPage.jsx
 * ---------------------------------------------------------------------------
 * Admin Restaurant Users — migrated from admin/users/users.js.
 * Lists ALL restaurant users across every restaurant with delete capability.
 */
import { useEffect, useState, useCallback } from 'react';
import { Loading, ErrorBox, EmptyState } from '../../components/states.jsx';
import { API } from '../../api/endpoints.js';
import { useI18n } from '../../context/I18nContext.jsx';
import { StatusBadge } from '../../components/ui.jsx';
import { ConfirmDialog } from '../../components/Modal.jsx';

function fmtDate(iso) {
  if (!iso) return '—';
  try { return new Date(iso).toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric' }); }
  catch { return iso; }
}

export default function AdminUsersPage() {
  const { t, biz } = useI18n();
  const [users, setUsers] = useState(null);
  const [error, setError] = useState('');
  const [confirmDelete, setConfirmDelete] = useState(null);

  const loadUsers = useCallback(async () => {
    try {
      const data = await API.adminListUsers();
      setUsers((data && data.users) || []);
    } catch (e) {
      setError(e.message || 'Failed to load users.');
      setUsers([]);
    }
  }, []);

  useEffect(() => { loadUsers(); }, [loadUsers]);

  const handleDelete = async () => {
    if (!confirmDelete) return;
    try {
      await API.adminDeleteUser(confirmDelete.id);
      setConfirmDelete(null);
      await loadUsers();
    } catch (e) {
      setConfirmDelete(null);
      setError(e.message || 'Failed to delete user.');
    }
  };

  return (
    <>
      <div className="page-title-row"><h1>{t('admin.page.users')}</h1></div>
      <div className="admin-section">
        <h2>{t('restaurant.section.restaurant_users_list')}</h2>
        {error ? <ErrorBox>{error}</ErrorBox> : null}
        {!users && !error ? <Loading /> : null}
        {users && users.length === 0 && !error ? <EmptyState><p>{t('react.no_restaurant_users')}</p></EmptyState> : null}
        {users && users.length > 0 ? (
          <div className="admin-table-wrap">
            <table className="admin-table">
              <thead><tr>
                <th>{t('shared.username')}</th><th>{t('admin.table.role')}</th>
                <th>{t('admin.table.restaurant')}</th><th>{t('admin.table.branches')}</th>
                <th>{t('shared.status')}</th><th>{t('shared.date')}</th>
                <th>{t('admin.table.created_by')}</th><th>{t('shared.actions')}</th>
              </tr></thead>
              <tbody>
                {users.map((u) => {
                  const branchList = (u.branches || []).join(', ') || '—';
                  return (
                    <tr key={u.id}>
                      <td><strong>{u.username}</strong></td>
                      <td><span className="status-pill active">{u.role === 'PRIMARY_USER' ? t('admin.option.primary_user') : t('admin.option.branch_user')}</span></td>
                      <td>{biz(u, 'restaurant_name') || `ID ${u.restaurant_id}`}</td>
                      <td>{branchList}</td>
                      <td><StatusBadge status={String(u.status || '').toUpperCase()} /></td>
                      <td>{fmtDate(u.created_at)}</td>
                      <td>{u.created_by || '—'}</td>
                      <td>
                        <button className="btn btn-ghost btn-sm" onClick={() => setConfirmDelete(u)}>
                          {t('shared.delete')}
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : null}
      </div>

      <ConfirmDialog
        open={!!confirmDelete}
        title={t('shared.delete')}
        message={`${t('react.confirm_delete_user')} "${confirmDelete?.username || ''}"?`}
        confirmLabel={t('shared.delete')}
        danger
        onConfirm={handleDelete}
        onCancel={() => setConfirmDelete(null)}
      />
    </>
  );
}
