/**
 * RestaurantUsersPage.jsx - PRIMARY_USER: list/create/edit/delete Restaurant Users.
 * Mirrors restaurant-users/restaurant-users.js
 */
import { useState, useEffect, useCallback } from 'react';
import { API } from '../../api/endpoints.js';
import { useAuth } from '../../context/AuthContext.jsx';
import { useI18n } from '../../context/I18nContext.jsx';
import { useToast } from '../../context/ToastContext.jsx';
import { DataTable, StatusBadge } from '../../components/ui.jsx';
import Modal, { ConfirmDialog, Flash } from '../../components/Modal.jsx';
import { ErrorBox, Loading } from '../../components/states.jsx';
import { isStrongPassword } from '../../utils/validation.js';

function fmtDate(iso) {
  if (!iso) return '—';
  try { return new Date(iso).toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric' }); }
  catch { return '—'; }
}

export default function RestaurantUsersPage() {
  const { user } = useAuth();
  const { t } = useI18n();
  const rid = user?.restaurant_id;
  const [users, setUsers] = useState(null);
  const [loading, setLoading] = useState(true);
  const [msg, setMsgRaw] = useState({ message: '', type: '' });
  const { showToast } = useToast();
  const setMsg = (m) => {
    setMsgRaw(m);
    if (m && m.message) showToast(m.message, null, m.type || 'info');
  };
  const [formErr, setFormErr] = useState('');
  const [createOpen, setCreateOpen] = useState(false);
  const [un, setUn] = useState('');
  const [pw, setPw] = useState('');
  const [busy, setBusy] = useState(false);
  const [delDlg, setDelDlg] = useState(null);
  const [delBusy, setDelBusy] = useState(false);

  const load = useCallback(async () => {
    if (!rid) return;
    setLoading(true);
    try {
      const data = await API.listPrimaryUsers(rid);
      setUsers((data && data.users) || []);
      setFormErr('');
    } catch (e) { setUsers([]); setFormErr(e.message || t('shared.error')); }
    finally { setLoading(false); }
  }, [rid, t]);
  useEffect(() => { load(); }, [load]);

  const createUser = async () => {
    if (!un.trim() || !pw) { setFormErr(t('shared.error')); return; }
    if (!isStrongPassword(pw)) { setFormErr(t('shared.password_rule')); return; }
    setBusy(true); setFormErr('');
    try {
      await API.createUser({ username: un.trim(), password: pw, role: 'PRIMARY_USER' });
      setMsg({ message: t('react.created_success'), type: 'success' });
      setCreateOpen(false); setUn(''); setPw('');
      await load();
    } catch (e) { setFormErr(e.message || t('shared.error')); }
    finally { setBusy(false); }
  };

  const deleteUser = async (id) => {
    setDelBusy(true);
    try {
      await API.deleteUser(id);
      setMsg({ message: t('react.deleted_success'), type: 'success' });
      setDelDlg(null);
      await load();
    } catch (e) { setMsg({ message: e.message || t('shared.error'), type: 'error' }); }
    finally { setDelBusy(false); }
  };

  const columns = [
    { key: 'id', label: t('shared.id') },
    { key: 'username', label: t('shared.username') },
    { key: 'role', label: t('shared.role'), render: (u) => <StatusBadge status={u.role} /> },
    { key: 'status', label: t('shared.status'), render: (u) => <StatusBadge status={u.status} /> },
    { key: 'created_at', label: t('shared.created'), render: (u) => fmtDate(u.created_at) },
    {
      key: 'actions', label: t('shared.actions'),
      render: (u) => (
        <div className="admin-row-actions">
          <button type="button" className="btn btn-ghost btn-xs text-danger" onClick={() => setDelDlg({ id: u.id, username: u.username })}>
            {t('shared.delete')}
          </button>
        </div>
      )
    }
  ];

  return (
    <>
      <div className="page-title-row">
        <h1>{t('restaurant.page.restaurant_users')}</h1>
      </div>
      <Flash message={msg.message} type={msg.type} />

      <div className="admin-section">
        <h2>{t('restaurant.section.create_restaurant_user')}</h2>
        <p className="text-muted">{t('restaurant.help.auto_id')}</p>
        <button type="button" className="btn btn-primary" onClick={() => setCreateOpen(true)}>
          {t('restaurant.btn.create_restaurant_user')}
        </button>
        <Modal
          open={createOpen}
          title={t('restaurant.section.create_restaurant_user')}
          onClose={() => { setCreateOpen(false); setFormErr(''); setUn(''); setPw(''); }}
          footer={<>
            <button type="button" className="secondary-action" disabled={busy} onClick={() => setCreateOpen(false)}>{t('shared.cancel')}</button>
            <button type="button" className="primary-btn" disabled={busy} onClick={createUser}>{busy ? t('shared.loading') : t('restaurant.btn.create_restaurant_user')}</button>
          </>}
        >
          <div className="admin-form">
            <div className="form-row">
              <label className="field-label" htmlFor="ru">{t('shared.username')}</label>
              <input id="ru" type="text" autoComplete="off" value={un}
                disabled={busy} onChange={(e) => setUn(e.target.value)} />
            </div>
            <div className="form-row">
              <label className="field-label" htmlFor="rp">{t('shared.password')}</label>
              <input id="rp" type="password" autoComplete="new-password" value={pw}
                disabled={busy} onChange={(e) => setPw(e.target.value)} />
              <small className="text-muted">{t('shared.password_rule')}</small>
            </div>
            {formErr ? <ErrorBox>{formErr}</ErrorBox> : null}
          </div>
        </Modal>
      </div>

      <div className="admin-section">
        <h2>{t('restaurant.section.restaurant_users_list')}</h2>
        <DataTable columns={columns} rows={users} loading={loading}
          emptyMessage={t('react.no_restaurant_users')} />
      </div>

      <ConfirmDialog
        open={!!delDlg} title={t('shared.delete')}
        message={t('react.confirm_delete_user')}
        confirmLabel={t('shared.delete')} danger busy={delBusy}
        onConfirm={() => delDlg && deleteUser(delDlg.id)} onCancel={() => setDelDlg(null)}
      />
    </>
  );
}
