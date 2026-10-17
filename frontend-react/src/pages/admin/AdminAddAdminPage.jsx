/**
 * src/pages/admin/AdminAddAdminPage.jsx
 * ---------------------------------------------------------------------------
 * Add Administrator — migrated from admin/add-admin/add-admin.js.
 */
import { useState } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { API } from '../../api/endpoints.js';
import { useI18n } from '../../context/I18nContext.jsx';
import { useToast } from '../../context/ToastContext.jsx';
import { ErrorBox, SuccessBox } from '../../components/states.jsx';
import { isStrongPassword } from '../../utils/validation.js';

export default function AdminAddAdminPage() {
  const { t } = useI18n();
  const { showToast } = useToast();
  const navigate = useNavigate();
  const [form, setForm] = useState({ username: '', password: '', confirm_password: '', status: 'ACTIVE' });
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [busy, setBusy] = useState(false);

  const update = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError(''); setSuccess('');
    if (form.password !== form.confirm_password) { setError(t('admin.msg.passwords_mismatch')); return; }
    if (!isStrongPassword(form.password)) { setError(t('shared.password_rule')); return; }
    setBusy(true);
    try {
      const payload = { username: form.username, password: form.password, status: form.status };
      await API.createAdmin(payload);
      setSuccess(t('react.created_success')); showToast(t('react.created_success'), null, 'success');
      setTimeout(() => navigate('/admin/admins'), 900);
    } catch (err) {
      const emsg = err.message || t('shared.error'); setError(emsg); showToast(emsg, null, 'error');
    } finally { setBusy(false); }
  };

  return (
    <>
      <div className="page-title-row">
        <h1>{t('admin.page.add_admin')}</h1>
        <Link className="btn btn-ghost" to="/admin/admins">← {t('admin.btn.back_admins')}</Link>
      </div>
      <div className="admin-section">
        <h2>{t('admin.section.new_admin')}</h2>
        <form className="form-grid" onSubmit={handleSubmit}>
          <div className="field">
            <label>{t('shared.username')}</label>
            <input type="text" required autoComplete="off" value={form.username} onChange={update('username')} />
          </div>
          <div className="field">
            <label>{t('shared.password')}</label>
            <input type="password" required minLength={6} value={form.password} onChange={update('password')} />
          </div>
          <div className="field">
            <label>{t('shared.confirm_password')}</label>
            <input type="password" required minLength={6} value={form.confirm_password} onChange={update('confirm_password')} />
          </div>
          <div className="field">
            <label>{t('shared.status')}</label>
            <select value={form.status} onChange={update('status')}>
              <option value="ACTIVE">{t('shared.active')}</option>
              <option value="INACTIVE">{t('shared.inactive')}</option>
            </select>
          </div>
          {error ? <ErrorBox>{error}</ErrorBox> : null}
          {success ? <SuccessBox>{success}</SuccessBox> : null}
          <div className="form-actions">
            <button type="submit" className="btn btn-primary" disabled={busy}>
              {busy ? t('shared.loading') : t('admin.btn.create_admin')}
            </button>
            <Link to="/admin/admins" className="btn btn-ghost">{t('shared.cancel')}</Link>
          </div>
        </form>
      </div>
    </>
  );
}
