/**
 * UserInfoPage.jsx - Shared by PRIMARY_USER and BRANCH_USER.
 * View own account details + change own password.
 * Mirrors user-info/user-info.js
 */
import { useState, useEffect } from 'react';
import { API } from '../../api/endpoints.js';
import { useAuth } from '../../context/AuthContext.jsx';
import { useI18n } from '../../context/I18nContext.jsx';
import { useToast } from '../../context/ToastContext.jsx';
import { ErrorBox, Loading, SuccessBox } from '../../components/states.jsx';
import { isStrongPassword } from '../../utils/validation.js';
import { Flash } from '../../components/Modal.jsx';

export default function UserInfoPage() {
  const { user } = useAuth();
  const { t } = useI18n();
  const [msg, setMsgRaw] = useState({ message: '', type: '' });
  const { showToast } = useToast();
  const setMsg = (m) => {
    setMsgRaw(m);
    if (m && m.message) showToast(m.message, null, m.type || 'info');
  };
  const [formErr, setFormErr] = useState('');
  const [currentPw, setCurrentPw] = useState('');
  const [newPw, setNewPw] = useState('');
  const [confirmPw, setConfirmPw] = useState('');
  const [busy, setBusy] = useState(false);

  const changePassword = async () => {
    if (!currentPw || !newPw || !confirmPw) { setFormErr(t('shared.error')); return; }
    if (!isStrongPassword(newPw)) { setFormErr(t('shared.password_rule')); return; }
    if (newPw !== confirmPw) { setFormErr(t('shared.passwords_not_match')); return; }
    setBusy(true); setFormErr('');
    try {
      await API.changeMyPassword({ current_password: currentPw, new_password: newPw, confirm_password: confirmPw });
      setMsg({ message: t('shared.password_changed'), type: 'success' });
      setCurrentPw(''); setNewPw(''); setConfirmPw('');
    } catch (e) { setFormErr(e.message || t('shared.error')); }
    finally { setBusy(false); }
  };

  return (
    <>
      <div className="page-title-row">
        <h1>{t('shared.user_info')}</h1>
      </div>
      <Flash message={msg.message} type={msg.type} />

      <div className="admin-section">
        <h2>{t('shared.my_account')}</h2>
        {user ? (
          <div className="admin-form">
            <div className="form-row">
              <label className="field-label">{t('shared.username')}</label>
              <span>{user.username}</span>
            </div>
            <div className="form-row">
              <label className="field-label">{t('shared.role')}</label>
              <span>{user.role}</span>
            </div>
            {user.branch_id && (
              <div className="form-row">
                <label className="field-label">{t('shared.branch')}</label>
                <span>{user.branch_id}</span>
              </div>
            )}
            <div className="form-row">
              <label className="field-label">{t('shared.status')}</label>
              <span>{user.status}</span>
            </div>
            <div className="form-row">
              <label className="field-label">{t('shared.created')}</label>
              <span>{user.created_at ? new Date(user.created_at).toLocaleDateString() : '—'}</span>
            </div>
          </div>
        ) : (
          <Loading />
        )}
      </div>

      <div className="admin-section">
        <h2>{t('shared.change_password')}</h2>
        <form className="admin-form" onSubmit={(e) => { e.preventDefault(); changePassword(); }}>
          <div className="form-row">
            <label className="field-label" htmlFor="cp">{t('shared.current_password')}</label>
            <input id="cp" type="password" autoComplete="current-password" value={currentPw}
              disabled={busy} onChange={(e) => setCurrentPw(e.target.value)} />
          </div>
          <div className="form-row">
            <label className="field-label" htmlFor="np">{t('shared.new_password')}</label>
            <input id="np" type="password" autoComplete="new-password" value={newPw}
              disabled={busy} onChange={(e) => setNewPw(e.target.value)} />
          </div>
          <div className="form-row">
            <label className="field-label" htmlFor="cfp">{t('shared.confirm_password')}</label>
            <input id="cfp" type="password" autoComplete="new-password" value={confirmPw}
              disabled={busy} onChange={(e) => setConfirmPw(e.target.value)} />
          </div>
          {formErr ? <ErrorBox>{formErr}</ErrorBox> : null}
          <button type="submit" className="btn btn-primary" disabled={busy}>
            {busy ? t('shared.loading') : t('shared.save_changes')}
          </button>
        </form>
      </div>
    </>
  );
}
