/**
 * src/pages/admin/AdminInfoPage.jsx
 * ---------------------------------------------------------------------------
 * Admin Info — migrated from admin/info/admin-info.js.
 * Shows current admin, change own password, reset another admin's password.
 */
import { useEffect, useState } from 'react';
import { API } from '../../api/endpoints.js';
import { useAuth } from '../../context/AuthContext.jsx';
import { useI18n } from '../../context/I18nContext.jsx';
import { Loading, ErrorBox, SuccessBox } from '../../components/states.jsx';
import { isStrongPassword } from '../../utils/validation.js';
import { useToast } from '../../context/ToastContext.jsx';

export default function AdminInfoPage() {
  const { user } = useAuth();
  const { t } = useI18n();
  const { showToast } = useToast();
  const [admins, setAdmins] = useState([]);
  const [loadingAdmins, setLoadingAdmins] = useState(true);
  const [selectedAdminId, setSelectedAdminId] = useState('');
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [changeStatus, setChangeStatus] = useState(null);
  const [resetStatus, setResetStatus] = useState(null);
  const [resetNewPassword, setResetNewPassword] = useState('');
  const [resetConfirmPassword, setResetConfirmPassword] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    (async () => {
      try {
        const data = await API.listAdmins();
        const all = (data && data.admins) || [];
        setAdmins(all.filter((a) => a.id !== user?.id));
      } catch { /* non-fatal */ }
      setLoadingAdmins(false);
    })();
  }, [user?.id]);

  const handleChangePassword = async (e) => {
    e.preventDefault();
    setChangeStatus(null);
    if (newPassword !== confirmPassword) { setChangeStatus({ type: 'error', msg: t('admin.msg.passwords_mismatch') }); showToast(t('admin.msg.passwords_mismatch'), null, 'error'); return; }
    setBusy(true);
    try {
      await API.changeAdminPassword({ current_password: currentPassword, new_password: newPassword });
      setChangeStatus({ type: 'success', msg: t('shared.password_changed') });
      showToast(t('shared.password_changed'), null, 'success');
      setCurrentPassword(''); setNewPassword(''); setConfirmPassword('');
    } catch (err) {
      const msg = err.message || t('shared.password_failed');
      setChangeStatus({ type: 'error', msg });
      showToast(msg, null, 'error');
    } finally { setBusy(false); }
  };

  const handleResetPassword = async (e) => {
    e.preventDefault();
    setResetStatus(null);
    if (!selectedAdminId) { setResetStatus({ type: 'error', msg: t('admin.msg.select_admin_to_reset') }); return; }
    if (!isStrongPassword(resetNewPassword)) { setResetStatus({ type: 'error', msg: t('shared.password_rule') }); return; }
    if (resetNewPassword !== resetConfirmPassword) { setResetStatus({ type: 'error', msg: t('admin.msg.passwords_mismatch') }); return; }
    setBusy(true);
    try {
      await API.resetAdminPassword(selectedAdminId, { new_password: resetNewPassword });
      setResetStatus({ type: 'success', msg: t('react.password_reset_ok') });
      showToast(t('react.password_reset_ok'), null, 'success');
      setSelectedAdminId('');
      setResetNewPassword('');
      setResetConfirmPassword('');
    } catch (err) {
      const msg = err.message || t('admin.msg.reset_password_failed');
      setResetStatus({ type: 'error', msg });
      showToast(msg, null, 'error');
    } finally { setBusy(false); }
  };

  return (
    <>
      <div className="page-title-row"><h1>{t('admin.page.admin_info')}</h1></div>

      <div className="admin-section">
        <h2>{t('admin.section.my_account')}</h2>
        <div className="admin-row">
          {t('admin.msg.signed_in_as')} <strong>{user?.username || '—'}</strong>
          &nbsp;<span className="status-pill active">ADMIN</span>
          &nbsp;({t('shared.user_id')} {user?.id})
        </div>
      </div>

      <div className="admin-section">
        <h2>{t('admin.section.change_password')}</h2>
        <form className="form-shell" onSubmit={handleChangePassword} noValidate>
          <div className="field full">
            <label>{t('admin.label.current_password')}</label>
            <input type="password" required value={currentPassword} onChange={(e) => setCurrentPassword(e.target.value)} />
          </div>
          <div className="field full">
            <label>{t('admin.label.new_password')}</label>
            <input type="password" required value={newPassword} onChange={(e) => setNewPassword(e.target.value)} />
          </div>
          <div className="field full">
            <label>{t('admin.label.confirm_password')}</label>
            <input type="password" required value={confirmPassword} onChange={(e) => setConfirmPassword(e.target.value)} />
          </div>
          {changeStatus ? (
            changeStatus.type === 'success' ? <SuccessBox>{changeStatus.msg}</SuccessBox> : <ErrorBox>{changeStatus.msg}</ErrorBox>
          ) : null}
          <button type="submit" className="btn btn-primary" disabled={busy}>
            {busy ? t('shared.loading') : t('admin.btn.change_password')}
          </button>
        </form>
      </div>

      <div className="admin-section">
        <h2>{t('admin.section.reset_password')}</h2>
        <p className="text-muted" style={{ marginBottom: 12 }}>{t('admin.msg.reset_hint')}</p>
        <form className="form-shell" onSubmit={handleResetPassword} noValidate>
          <div className="field full">
            <label>{t('admin.msg.admin')}</label>
            {loadingAdmins ? <Loading /> : (
              <select value={selectedAdminId} onChange={(e) => setSelectedAdminId(e.target.value)} required>
                <option value="">{t('shared.select')}...</option>
                {admins.map((a) => <option key={a.id} value={a.id}>{a.username}</option>)}
              </select>
            )}
          </div>
          <div className="field full">
            <label>{t('admin.label.new_password')}</label>
            <input
              type="password"
              autoComplete="new-password"
              required
              value={resetNewPassword}
              onChange={(e) => setResetNewPassword(e.target.value)}
              placeholder={t('shared.password_rule')}
            />
            <small className="text-muted">{t('shared.password_rule')}</small>
          </div>
          <div className="field full">
            <label>{t('admin.label.confirm_password')}</label>
            <input
              type="password"
              autoComplete="new-password"
              required
              value={resetConfirmPassword}
              onChange={(e) => setResetConfirmPassword(e.target.value)}
            />
          </div>
          {resetStatus ? (
            resetStatus.type === 'success' ? <SuccessBox>{resetStatus.msg}</SuccessBox> : <ErrorBox>{resetStatus.msg}</ErrorBox>
          ) : null}
          <button type="submit" className="btn btn-primary" disabled={busy}>
            {busy ? t('shared.loading') : t('admin.btn.reset_password')}
          </button>
        </form>
      </div>
    </>
  );
}
