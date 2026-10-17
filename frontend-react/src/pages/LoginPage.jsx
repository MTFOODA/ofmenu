/**
 * src/pages/LoginPage.jsx
 * ---------------------------------------------------------------------------
 * React login page — faithful port of login/login.html + auth/auth.js.
 *
 * Provides two authentication paths for CUSTOMER accounts:
 *   1. Email/password  → POST /api/auth/login (unified endpoint)
 *   2. Google Sign-In  → GIS credential callback → POST /api/auth/google
 *
 * The Google button uses the official Google Identity Services (GIS)
 * renderButton() flow — it triggers the real Google authentication popup.
 * Google One Tap (prompt()) is intentionally NOT used.
 *
 * The button label is ALWAYS English, independent of the app's UI language:
 *   • GIS client script is loaded with `?hl=en` (Google's documented way to
 *     pin the button language pack — see the note at the script's creation).
 *   • renderButton() passes `locale: 'en'` and `text: 'continue_with'`.
 * The surrounding app is free to be Arabic; the button is not.
 */
import { useMemo, useState, useEffect, useRef, useCallback } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { useAuth } from '../context/AuthContext.jsx';
import { useI18n } from '../context/I18nContext.jsx';
import { useToast } from '../context/ToastContext.jsx';
import { ErrorBox, SuccessBox } from '../components/states.jsx';
import { mapServerRedirect } from '../routes/guards.jsx';
import { API } from '../api/endpoints.js';

export default function LoginPage() {
  const { login, setUser, setStatus, setPreferences } = useAuth();
  const { t } = useI18n();
  const { showToast } = useToast();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();

  /* All hooks at the top level — proper React rules of hooks. */
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [googleLoading, setGoogleLoading] = useState(false);
  const [googleError, setGoogleError] = useState('');

  const googleInitialized = useRef(false);
  const googleContainerRef = useRef(null);

  /* Stable handler for the GIS credential callback. Google error messages
     stay English here so a post-selection callback never depends on a
     translation function from a stale render/context. */
  const handleGoogleLogin = useCallback(async (idToken) => {
    const fallbackMessage = 'Google Sign-In failed. Please try again.';
    if (typeof idToken !== 'string' || !idToken.trim()) {
      setGoogleError('Google Sign-In did not return a valid credential. Please try again.');
      setGoogleLoading(false);
      return;
    }

    setGoogleLoading(true);
    setGoogleError('');
    try {
      if (typeof API.googleLogin !== 'function') {
        throw new Error('Google Sign-In is unavailable. Please try again.');
      }

      const result = await API.googleLogin(idToken);
      if (result && result.ok && result.password_required) {
        setGoogleLoading(false);
        navigate(result.redirect || '/customer/password-setup', {
          replace: true,
          state: { googleUser: result.user },
        });
      } else if (result && result.ok && result.user) {
        setUser(result.user);
        if (result.preferences) {
          setPreferences({
            language: result.preferences.language || 'en',
            theme: result.preferences.theme || 'light',
          });
        }
        setStatus('authenticated');
        navigate('/customer', { replace: true });
      } else {
        setGoogleError((result && result.error) || fallbackMessage);
        setGoogleLoading(false);
      }
    } catch (err) {
      setGoogleError((err && err.message) || fallbackMessage);
      setGoogleLoading(false);
    }
  }, [navigate, setPreferences, setStatus, setUser]);

  /* Pass this function itself to GIS. GIS calls it with the credential
     response after account selection. */
  const handleGoogleCredential = useCallback((response) => {
    const credential = response && response.credential;
    if (typeof credential !== 'string' || !credential.trim()) {
      setGoogleLoading(false);
      setGoogleError('Google Sign-In did not return a valid credential. Please try again.');
      return;
    }
    handleGoogleLogin(credential);
  }, [handleGoogleLogin]);


  /* GIS initialization effect — loads the official Google Identity Services
     script, waits until its API is available, and renders the official popup
     button. The client ID is supplied only through Vite's public environment. */
  useEffect(() => {
    const CLIENT_ID = import.meta.env.VITE_GOOGLE_CLIENT_ID;

    if (!CLIENT_ID) {
      setGoogleError('Google Sign-In is not configured. Please contact the administrator.');
      return undefined;
    }

    let cancelled = false;
    let script;
    let timeoutId;

    const isGisReady = () => Boolean(
      window.google
      && window.google.accounts
      && window.google.accounts.id
      && typeof window.google.accounts.id.initialize === 'function'
      && typeof window.google.accounts.id.renderButton === 'function'
    );

    const showGoogleError = () => {
      if (!cancelled) {
        setGoogleLoading(false);
        setGoogleError('Google Sign-In could not be started. Please try again.');
      }
    };

    const initializeGis = () => {
      if (cancelled || googleInitialized.current) return;
      if (!isGisReady() || !googleContainerRef.current) {
        showGoogleError();
        return;
      }

      try {
        window.google.accounts.id.initialize({
          client_id: CLIENT_ID,
          callback: handleGoogleCredential,
          auto_select: false,
          cancel_on_tap_outside: true,
        });

        /* Defensive: drop any previously mounted GIS iframe before rendering so
           EXACTLY ONE official button exists and no stale instance (possibly
           rendered under a different language context) can survive a remount. */
        if (googleContainerRef.current) {
          googleContainerRef.current.innerHTML = '';
        }

        window.google.accounts.id.renderButton(googleContainerRef.current, {
          theme: 'outline',
          size: 'large',
          text: 'continue_with',
          width: '100%',
          /* Paired with the `?hl=en` script URL set above — Google requires both
             to pin the button language. Keep these two in sync. */
          locale: 'en',
        });
        googleInitialized.current = true;
      } catch {
        showGoogleError();
      }
    };

    if (isGisReady()) {
      initializeGis();
      return undefined;
    }

    // Reuse a script left by a previous mount instead of creating a duplicate.
    script = document.querySelector('script[data-google-gis-client]');
    if (!script) {
      script = document.createElement('script');
      /* ROOT CAUSE of the Arabic Google button (fixed here):
         Google Identity Services resolves the button's language pack from the
         `hl` query parameter of THIS SCRIPT URL, falling back to the hosting
         page / browser language. PreferencesContext sets <html lang="ar"
         dir="rtl">, so the button rendered in Arabic. Passing `locale: 'en'`
         alone to renderButton() was not reliably overriding the script-level
         language pack. Google documents that pinning the language requires BOTH
         the `hl` script parameter and the `locale` property:
           <script src="https://accounts.google.com/gsi/client?hl=en" async>
           renderButton(el, { locale: 'en' })
         Keep `?hl=en` here whenever the locale option is 'en'. */
      script.src = 'https://accounts.google.com/gsi/client?hl=en';
      script.async = true;
      script.defer = true;
      script.dataset.googleGisClient = 'true';
      document.body.appendChild(script);
    }

    script.addEventListener('load', initializeGis, { once: true });
    script.addEventListener('error', showGoogleError, { once: true });

    // The load event can race with the API becoming usable. Bound the wait so
    // a blocked/failed script produces a visible error instead of a blank UI.
    timeoutId = window.setTimeout(() => {
      if (!isGisReady()) showGoogleError();
      else initializeGis();
    }, 10000);

    return () => {
      cancelled = true;
      window.clearTimeout(timeoutId);
      script.removeEventListener('load', initializeGis);
      script.removeEventListener('error', showGoogleError);
    };
  }, [handleGoogleCredential]);

  const notice = useMemo(() => {
    if (searchParams.get('registered') === '1') return t('customer.auth.registered');
    if (searchParams.get('logged_out') === '1') return t('customer.auth.logged_out');
    return '';
  }, [searchParams, t]);

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (!username.trim() || !password) {
      setError(t('customer.auth.fill_both'));
      showToast(t('customer.auth.fill_both'), null, 'warning');
      return;
    }
    setSubmitting(true);
    setError('');
    try {
      const result = await login(username.trim(), password);
      if (!result || !result.ok || !result.user) {
        setError(t('customer.auth.invalid'));
        showToast(t('customer.auth.invalid'), null, 'error');
        setSubmitting(false);
        return;
      }
      const reactRoute = mapServerRedirect(result.redirect);
      navigate(reactRoute || result.redirect || '/login', { replace: true });
    } catch (err) {
      const msg = err.isNetworkError
        ? err.message
        : err.status === 403
          ? err.message || t('customer.auth.disabled')
          : err.message || t('customer.auth.invalid');
      setError(msg);
      showToast(msg, null, 'error');
      setSubmitting(false);
    }
  };

  return (
    <main className='login-shell'>
      <div className='auth-card'>
        <div className='brand-block'>
          <div className='brand-icon'>🌴</div>
          <div>
            <p className='brand-label'>{t('customer.auth.brand')}</p>
            <h1>{t('customer.nav.menu')}</h1>
          </div>
        </div>

        <form onSubmit={handleSubmit} noValidate>
          <label className='field-label' htmlFor='username'>{t('shared.username')}</label>
          <div className='input-wrap'>
            <input
              id='username' name='username' type='text'
              placeholder={t('customer.auth.username_placeholder')}
              autoComplete='username' required
              value={username} onChange={(e) => setUsername(e.target.value)}
            />
          </div>

          <label className='field-label' htmlFor='password'>{t('shared.password')}</label>
          <div className='input-wrap'>
            <input
              id='password' name='password' type='password' placeholder='••••••'
              autoComplete='current-password' required
              value={password} onChange={(e) => setPassword(e.target.value)}
            />
          </div>

          {error ? <ErrorBox>{error}</ErrorBox> : null}
          {notice ? <SuccessBox>{notice}</SuccessBox> : null}

          <button type='submit' className='login-btn' disabled={submitting}>
            {submitting ? t('customer.auth.signing_in') : t('customer.auth.login_btn')}
          </button>
        </form>

        <p className='demo-note'>
          <Link to='/register'>{t('customer.auth.create_account')}</Link>
        </p>

        <div className='google-auth-wrapper'>
          <div className='google-divider'>OR</div>
          {/* Official Google Sign-In button rendered by GIS via renderButton().
              Keep this label English-only; the application language must not
              change the Google button presentation. */}
          <div
            ref={googleContainerRef}
            className={googleLoading ? 'google-btn loading' : 'google-btn'}
            aria-label="Continue with Google"
          />
          {googleError ? <div className='google-error'>{googleError}</div> : null}
        </div>
      </div>
    </main>
  );
}
