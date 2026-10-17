import { useEffect, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { API } from '../../api/endpoints.js';
import { useAuth } from '../../context/AuthContext.jsx';
import { useI18n } from '../../context/I18nContext.jsx';
import { ErrorBox } from '../../components/states.jsx';
import { isStrongPassword } from '../../utils/validation.js';

export default function GooglePasswordSetupPage() {
  const { t } = useI18n();
  const { setUser, setPreferences, setStatus, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const googleUser = location.state && location.state.googleUser;
  const [username, setUsername] = useState(googleUser?.username || '');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    API.getGooglePasswordSetup()
      .then((result) => {
        if (!active) return;
        if (result && result.user && result.user.username) {
          setUsername(result.user.username);
        }
      })
      .catch((err) => {
        if (active) setError(err.message || t('shared.error'));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => { active = false; };
  }, [t]);

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError('');
    if (!username.trim() || !password || !confirmPassword) {
      setError(t('customer.auth.set_password_required'));
      return;
    }
    if (!isStrongPassword(password)) {
      setError(t('customer.auth.set_password_short'));
      return;
    }
    if (password !== confirmPassword) {
      setError(t('customer.auth.set_password_mismatch'));
      return;
    }

    setSubmitting(true);
    try {
      const result = await API.completeGooglePasswordSetup({
        username: username.trim(),
        password,
        confirm_password: confirmPassword,
      });
      if (!result || !result.ok || !result.user) {
        throw new Error((result && result.error) || t('shared.error'));
      }
      setUser(result.user);
      if (result.preferences) {
        setPreferences({
          language: result.preferences.language || 'en',
          theme: result.preferences.theme || 'light',
        });
      }
      setStatus('authenticated');
      navigate(result.redirect || '/customer', { replace: true });
    } catch (err) {
      if (err.status === 409) {
        setError(t('customer.auth.set_password_username_taken'));
      } else {
        setError(err.message || t('shared.error'));
      }
      setSubmitting(false);
    }
  };

  const handleBack = async () => {
    await logout();
    navigate('/login', { replace: true });
  };

  return (
    <main className="form-shell">
      <div className="page-header">
        <h1>{t('customer.auth.set_password_title')}</h1>
      </div>
      <p>{t('customer.auth.set_password_intro')}</p>

      {loading ? <p>Loading…</p> : null}
      {error ? <ErrorBox>{error}</ErrorBox> : null}

      {!loading ? (
        <form onSubmit={handleSubmit} noValidate>
          <div className="form-grid">
            <div className="field full">
              <label htmlFor="google-password-username">
                {t('customer.auth.set_password_username')}
              </label>
              <input
                id="google-password-username"
                name="username"
                type="text"
                autoComplete="username"
                required
                value={username}
                onChange={(event) => setUsername(event.target.value)}
              />
            </div>
            <div className="field">
              <label htmlFor="google-password">
                {t('customer.auth.set_password_password')}
              </label>
              <input
                id="google-password"
                name="password"
                type="password"
                autoComplete="new-password"
                required
                value={password}
                onChange={(event) => setPassword(event.target.value)}
              />
            </div>
            <div className="field">
              <label htmlFor="google-password-confirm">
                {t('customer.auth.set_password_confirm')}
              </label>
              <input
                id="google-password-confirm"
                name="confirm_password"
                type="password"
                autoComplete="new-password"
                required
                value={confirmPassword}
                onChange={(event) => setConfirmPassword(event.target.value)}
              />
            </div>
          </div>

          <div className="form-actions">
            <button type="button" className="secondary-action" onClick={handleBack} disabled={submitting}>
              {t('customer.auth.set_password_back')}
            </button>
            <button type="submit" className="primary-btn" disabled={submitting}>
              {submitting ? t('customer.auth.set_password_saving') : t('customer.auth.set_password_submit')}
            </button>
          </div>
        </form>
      ) : null}
    </main>
  );
}
