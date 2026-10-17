/**
 * src/pages/admin/AdminRestaurantUserPage.jsx
 * ---------------------------------------------------------------------------
 * Add Restaurant User — migrated from the inline form in restaurant-details.js.
 * Creates a PRIMARY_USER or BRANCH_USER for a specific restaurant.
 */
import { useEffect, useState } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import { API } from '../../api/endpoints.js';
import { useI18n } from '../../context/I18nContext.jsx';
import { useToast } from '../../context/ToastContext.jsx';
import { ErrorBox, SuccessBox, Loading } from '../../components/states.jsx';
import { isStrongPassword } from '../../utils/validation.js';

export default function AdminRestaurantUserPage() {
  const { id } = useParams();
  const restaurantId = Number(id);
  const { t } = useI18n();
  const { showToast } = useToast();
  const navigate = useNavigate();
  const [form, setForm] = useState({ username: '', password: '', confirm_password: '', role: 'PRIMARY_USER', branch_id: '' });
  const [branches, setBranches] = useState([]);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      try {
        const data = await API.listBranches(restaurantId);
        setBranches((data && data.branches) || []);
      } catch { /* non-fatal */ }
      setLoading(false);
    })();
  }, [restaurantId]);

  const update = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError(''); setSuccess('');
    if (form.password !== form.confirm_password) { setError(t('admin.msg.passwords_mismatch')); return; }
    if (!isStrongPassword(form.password)) { setError(t('shared.password_rule')); return; }
    if (form.role === 'BRANCH_USER' && !form.branch_id) { setError(t('admin.msg.select_branch')); return; }
    setBusy(true);
    try {
      const payload = { username: form.username, password: form.password, role: form.role };
      if (form.role === 'BRANCH_USER') payload.branch_id = Number(form.branch_id);
      await API.adminCreateRestaurantUser(restaurantId, payload);
      setSuccess(t('react.created_success')); showToast(t('react.created_success'), null, 'success');
      setTimeout(() => navigate(`/admin/restaurants/${restaurantId}`), 1000);
    } catch (err) {
      const emsg = err.message || t('shared.error'); setError(emsg); showToast(emsg, null, 'error');
    } finally { setBusy(false); }
  };

  return (
    <>
      <div className="page-title-row">
        <h1>{t('admin.btn.add_user')}</h1>
        <Link className="btn btn-ghost btn-sm" to={`/admin/restaurants/${restaurantId}`}>← {t('shared.back')}</Link>
      </div>
      <div className="admin-section">
        <h2>{t('admin.section.new_user')}</h2>
        {loading ? <Loading /> : (
          <form className="form-grid" onSubmit={handleSubmit}>
            <div className="field">
              <label>{t('shared.username')}</label>
              <input type="text" required value={form.username} onChange={update('username')} />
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
              <label>{t('admin.table.user_type')}</label>
              <select value={form.role} onChange={update('role')}>
                <option value="PRIMARY_USER">{t('admin.option.primary_user')}</option>
                <option value="BRANCH_USER">{t('admin.option.branch_user')}</option>
              </select>
            </div>
            {form.role === 'BRANCH_USER' ? (
              <div className="field">
                <label>{t('admin.table.branch')}</label>
                <select value={form.branch_id} onChange={update('branch_id')}>
                  <option value="">{t('shared.select')}...</option>
                  {branches.map((b) => <option key={b.id} value={b.id}>{biz(b, 'branch_name')}</option>)}
                </select>
              </div>
            ) : null}
            {error ? <ErrorBox>{error}</ErrorBox> : null}
            {success ? <SuccessBox>{success}</SuccessBox> : null}
            <div className="form-actions">
              <button type="submit" className="btn btn-primary" disabled={busy}>
                {busy ? t('shared.loading') : t('admin.btn.create_user')}
              </button>
              <Link to={`/admin/restaurants/${restaurantId}`} className="btn btn-ghost">{t('shared.cancel')}</Link>
            </div>
          </form>
        )}
      </div>
    </>
  );
}
