/**
 * BranchUsersPage.jsx - PRIMARY_USER: list/create/edit/delete Branch Users.
 * Mirrors branch-users/branch-users.js
 */
import { useState, useEffect, useCallback, useMemo } from 'react';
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

export default function BranchUsersPage() {
  const { user } = useAuth();
  const { t } = useI18n();
  const rid = user?.restaurant_id;
  const [users, setUsers] = useState(null);
  const [branches, setBranches] = useState([]);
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
  const [branchId, setBranchId] = useState('');
  const [busy, setBusy] = useState(false);
  const [delDlg, setDelDlg] = useState(null);
  const [rstDlg, setRstDlg] = useState(null);
  const [rstPw, setRstPw] = useState('');
  const [rstPwConfirm, setRstPwConfirm] = useState('');
  const [delBusy, setDelBusy] = useState(false);
  const [rstBusy, setRstBusy] = useState(false);

  const load = useCallback(async () => {
    if (!rid) return;
    setLoading(true);
    try {
      const [ud, bd] = await Promise.all([
        API.listBranchUsers(rid),
        API.listBranches(rid)
      ]);
      setUsers((ud && ud.users) || []);
      setBranches((bd && bd.branches) || []);
      setFormErr('');
    } catch (e) { setUsers([]); setBranches([]); setFormErr(e.message || t('shared.error')); }
    finally { setLoading(false); }
  }, [rid, t]);
  useEffect(() => { load(); }, [load]);

  const createUser = async () => {
    if (!un.trim() || !pw || !branchId) { setFormErr(t('shared.error')); return; }
    if (!isStrongPassword(pw)) { setFormErr(t('shared.password_rule')); return; }
    setBusy(true); setFormErr('');
    try {
      await API.createUser({ username: un.trim(), password: pw, role: 'BRANCH_USER', branch_id: Number(branchId) });
      setMsg({ message: t('react.created_success'), type: 'success' });
      setCreateOpen(false); setUn(''); setPw(''); setBranchId('');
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

  const resetPassword = async (id) => {
    if (!isStrongPassword(rstPw)) { setMsg({ message: t('shared.password_rule'), type: 'error' }); return; }
    if (rstPw !== rstPwConfirm) { setMsg({ message: t('shared.passwords_not_match'), type: 'error' }); return; }
    setRstBusy(true);
    try {
      await API.resetUserPassword(id, { new_password: rstPw });
      setMsg({ message: t('react.password_reset_ok'), type: 'success' });
      setRstDlg(null);
      setRstPw('');
      setRstPwConfirm('');
      await load();
    } catch (e) { setMsg({ message: e.message || t('shared.error'), type: 'error' }); }
    finally { setRstBusy(false); }
  };

  const branchOptions = branches.length === 0
    ? [{ value: '', label: t('react.no_branches_yet') }]
    : [{ value: '', label: t('shared.select') + '...' }, ...branches.map(b => ({ value: String(b.id), label: `${b.branch_name || b.name} (ID: ${b.id})` }))];

  const columns = useMemo(() => [
    { key: 'id', label: t('shared.id') },
    { key: 'username', label: t('shared.username') },
    { key: 'role', label: t('shared.role'), render: (u) => <StatusBadge status={u.role} /> },
    {
      key: 'branch', label: t('shared.branch'),
      render: (u) => {
        if (u.branches && u.branches.length) return u.branches.map(b => b.name || b.branch_name || `ID: ${b.id}`).join(', ');
        if (u.branch_id) {
          const branch = branches.find(b => String(b.id) === String(u.branch_id));
          return branch ? (branch.branch_name || branch.name || `ID: ${u.branch_id}`) : `ID: ${u.branch_id}`;
        }
        return '—';
      }
    },
    { key: 'status', label: t('shared.status'), render: (u) => <StatusBadge status={u.status} /> },
    { key: 'created_at', label: t('shared.created'), render: (u) => fmtDate(u.created_at) },
    {
      key: 'actions', label: t('shared.actions'),
      render: (u) => (
        <div className="admin-row-actions">
          <button type="button" className="btn btn-ghost btn-xs" onClick={() => setRstDlg({ id: u.id, username: u.username })}>
            {t('react.reset_password')}
          </button>
          <button type="button" className="btn btn-ghost btn-xs text-danger" onClick={() => setDelDlg({ id: u.id, username: u.username })}>
            {t('shared.delete')}
          </button>
        </div>
      )
    }
  ], [branches, t]);

  return (
    <>
      <div className="page-title-row">
        <h1>{t('branch.page.branch_users')}</h1>
      </div>
      <Flash message={msg.message} type={msg.type} />

      <div className="admin-section">
        <h2>{t('branch.section.create_branch_user')}</h2>
        <p className="text-muted">{t('branch.help.auto_id')}</p>
        <Modal
          open={createOpen}
          title={t('branch.section.create_branch_user')}
          onClose={() => { setCreateOpen(false); setFormErr(''); setUn(''); setPw(''); setBranchId(''); }}
          footer={<>
            <button type="button" className="secondary-action" disabled={busy} onClick={() => setCreateOpen(false)}>{t('shared.cancel')}</button>
            <button type="button" className="primary-btn" disabled={busy} onClick={createUser}>{busy ? t('shared.loading') : t('branch.btn.create_branch_user')}</button>
          </>}
        >
          <div className="admin-form">
            <div className="form-row">
              <label className="field-label" htmlFor="nu">{t('shared.username')}</label>
              <input id="nu" type="text" autoComplete="off" value={un} disabled={busy} onChange={(e) => setUn(e.target.value)} />
            </div>
            <div className="form-row">
              <label className="field-label" htmlFor="np">{t('shared.password')}</label>
              <input id="np" type="password" autoComplete="new-password" value={pw} disabled={busy} onChange={(e) => setPw(e.target.value)} />
              <small className="text-muted">{t('shared.password_rule')}</small>
            </div>
            <div className="form-row">
              <label className="field-label" htmlFor="nb">{t('shared.branch')}</label>
              <select id="nb" value={branchId} disabled={busy} onChange={(e) => setBranchId(e.target.value)}>
                {branchOptions.map(o => <option key={o.value} value={o.value}>{o.label}</option>)}
              </select>
            </div>
            {formErr ? <ErrorBox>{formErr}</ErrorBox> : null}
          </div>
        </Modal>
        <button type="button" className="btn btn-primary" onClick={() => setCreateOpen(true)}>{t('branch.btn.create_branch_user')}</button>
      </div>

      <div className="admin-section">
        <h2>{t('branch.section.branch_users_list')}</h2>
        <DataTable columns={columns} rows={users} loading={loading} emptyMessage={t('react.no_branch_users')} />
      </div>

      <ConfirmDialog
        open={!!delDlg} title={t('shared.delete')} message={t('react.confirm_delete_user')}
        confirmLabel={t('shared.delete')} danger busy={delBusy}
        onConfirm={() => delDlg && deleteUser(delDlg.id)} onCancel={() => setDelDlg(null)}
      />
      <Modal
        open={!!rstDlg}
        title={t('react.reset_password')}
        onClose={() => { setRstDlg(null); setRstPw(''); setRstPwConfirm(''); }}
        footer={<>
          <button type="button" className="secondary-action" disabled={rstBusy}
            onClick={() => { setRstDlg(null); setRstPw(''); setRstPwConfirm(''); }}>
            {t('shared.cancel')}
          </button>
          <button type="button" className="primary-btn" disabled={rstBusy}
            onClick={() => rstDlg && resetPassword(rstDlg.id)}>
            {rstBusy ? t('shared.loading') : t('react.reset_password')}
          </button>
        </>}
      >
        <div className="admin-form">
          <p className="text-muted">
            {rstDlg ? `${t('react.reset_password')}: ${rstDlg.username}` : ''}
          </p>
          <div className="form-row">
            <label className="field-label" htmlFor="rst-np">{t('admin.label.new_password')}</label>
            <input id="rst-np" type="password" autoComplete="new-password"
              value={rstPw} disabled={rstBusy}
              onChange={(e) => setRstPw(e.target.value)} />
            <small className="text-muted">{t('shared.password_rule')}</small>
          </div>
          <div className="form-row">
            <label className="field-label" htmlFor="rst-cp">{t('admin.label.confirm_password')}</label>
            <input id="rst-cp" type="password" autoComplete="new-password"
              value={rstPwConfirm} disabled={rstBusy}
              onChange={(e) => setRstPwConfirm(e.target.value)} />
          </div>
        </div>
      </Modal>
    </>
  );
}
