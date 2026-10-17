/**
 * src/pages/RegisterPage.jsx
 * ---------------------------------------------------------------------------
 * Faithful React port of login/register.html + register.js (customer
 * registration). Same client-side validation messages, same endpoint, same
 * success flow (redirect to login with ?registered=1).
 * NO language / theme toggles on this page (matches the legacy exclusion).
 */
import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { API } from '../api/endpoints.js';
import { useI18n } from '../context/I18nContext.jsx';
import { useToast } from '../context/ToastContext.jsx';
import { ErrorBox, SuccessBox } from '../components/states.jsx';
import { isStrongPassword } from '../utils/validation.js';

export default function RegisterPage() {
  const { t } = useI18n();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const [form, setForm] = useState({
    fullName: '', username: '', email: '',
    password: '', confirmPassword: '', phone: '', address: ''
  });
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const setField = (name) => (e) => setForm((prev) => ({ ...prev, [name]: e.target.value }));

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError('');
    setSuccess('');
    try {
      if (!form.fullName || !form.email || !form.password || !form.confirmPassword || !form.phone) {
        throw new Error(t('customer.reg.all_required'));
      }
      if (!isStrongPassword(form.password)) {
        throw new Error(t('customer.reg.password_short'));
      }
      if (form.password !== form.confirmPassword) {
        throw new Error(t('customer.reg.passwords_not_match'));
      }
      if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email)) {
        throw new Error(t('customer.reg.invalid_email'));
      }

      await API.customerRegister({
        name: form.fullName.trim(),
        username: form.username.trim(),
        email: form.email.trim(),
        phone: form.phone.trim(),
        password: form.password,
        confirm_password: form.confirmPassword
      });

      setSuccess(t('customer.reg.success'));
      showToast(t('customer.reg.success'), null, 'success');
      setTimeout(() => navigate('/login?registered=1'), 700);
    } catch (err) {
      const msg = err.message || t('shared.error');
      setError(msg);
      showToast(msg, null, 'error');
    }
  };

  return (
    <main className="form-shell">
      <div className="page-header">
        <h1>{t('customer.reg.title')}</h1>
      </div>

      <form onSubmit={handleSubmit} noValidate>
        <div className="form-grid">
          <div className="field full">
            <label htmlFor="fullName">{t('customer.reg.full_name')}</label>
            <input id="fullName" name="fullName" type="text" required
              value={form.fullName} onChange={setField('fullName')} />
          </div>
          <div className="field">
            <label htmlFor="username">{t('customer.reg.username')}</label>
            <input id="username" name="username" type="text" required
              value={form.username} onChange={setField('username')} />
          </div>
          <div className="field">
            <label htmlFor="email">{t('customer.reg.email')}</label>
            <input id="email" name="email" type="email" required
              value={form.email} onChange={setField('email')} />
          </div>
          <div className="field">
            <label htmlFor="password">{t('customer.reg.password')}</label>
            <input id="password" name="password" type="password" required
              value={form.password} onChange={setField('password')} />
          </div>
          <div className="field">
            <label htmlFor="confirmPassword">{t('customer.reg.confirm')}</label>
            <input id="confirmPassword" name="confirmPassword" type="password" required
              value={form.confirmPassword} onChange={setField('confirmPassword')} />
          </div>
          <div className="field">
            <label htmlFor="phone">{t('customer.reg.phone')}</label>
            <input id="phone" name="phone" type="tel" required
              value={form.phone} onChange={setField('phone')} />
          </div>
          <div className="field full">
            <label htmlFor="address">{t('customer.reg.address')}</label>
            <textarea id="address" name="address" value={form.address} onChange={setField('address')} />
          </div>
        </div>

        {error ? <ErrorBox>{error}</ErrorBox> : null}
        {success ? <SuccessBox>{success}</SuccessBox> : null}

        <div className="form-actions">
          <Link className="secondary-action" to="/login">{t('customer.reg.back_login')}</Link>
          <button type="submit" className="primary-btn" disabled={submitting}>
            {t('customer.reg.register_btn')}
          </button>
        </div>
      </form>
    </main>
  );
}
