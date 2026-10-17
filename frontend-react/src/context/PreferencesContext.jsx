/**
 * src/context/PreferencesContext.jsx
 * ---------------------------------------------------------------------------
 * Per-user language & theme — the React port of js/user-preferences.js.
 *
 * Rules (identical to the legacy system):
 *  • A user's choice is loaded only AFTER that user authenticates (/auth/me
 *    or the login response).
 *  • A user's choice is saved only to that user's own account row via
 *    POST /auth/preferences (backend resolves the account from the session).
 *  • Nothing is kept in shared browser-wide localStorage, so one account's
 *    Arabic/dark can never leak into another account's session.
 *  • On logout everything resets to defaults (en / light).
 *
 * Application (single centralized solution):
 *  • theme  → [data-theme="light|dark"] on <html>
 *  • language → [lang] + [dir] on <html> (ar → rtl) + I18nContext
 */
import { createContext, useCallback, useContext, useEffect, useMemo } from 'react';
import { API } from '../api/endpoints.js';
import { useAuth } from './AuthContext.jsx';

const PreferencesContext = createContext(null);

const VALID_LANGUAGE = { en: true, ar: true };
const VALID_THEME = { light: true, dark: true };

export function PreferencesProvider({ children }) {
  const { user, preferences, setPreferences: setAuthPreferences, status } = useAuth();

  const applyToDocument = useCallback((lang, theme) => {
    const langOk = VALID_LANGUAGE[lang] ? lang : 'en';
    const themeOk = VALID_THEME[theme] ? theme : 'light';
    const root = document.documentElement;
    root.setAttribute('lang', langOk);
    root.setAttribute('dir', langOk === 'ar' ? 'rtl' : 'ltr');
    root.setAttribute('data-theme', themeOk);
  }, []);

  // Apply on every preference change (and once on mount for the default).
  useEffect(() => {
    applyToDocument(preferences.language, preferences.theme);
  }, [preferences.language, preferences.theme, applyToDocument]);

  /** Change language immediately AND persist it for the authenticated user. */
  const setLanguage = useCallback(async (lang) => {
    if (!VALID_LANGUAGE[lang]) return;
    applyToDocument(lang, preferences.theme);
    setAuthPreferences((prev) => ({ ...prev, language: lang }));
    if (user) {
      try {
        await API.savePreferences({ language: lang, theme: preferences.theme });
      } catch (error) {
        // A failed save must never break the UI toggle; the in-memory choice
        // stays applied for this session (same behaviour as legacy UserPrefs).
        console.warn('[preferences] persist failed', error);
      }
    }
  }, [user, preferences.theme, applyToDocument, setAuthPreferences]);

  /** Change theme immediately AND persist it for the authenticated user. */
  const setTheme = useCallback(async (theme) => {
    if (!VALID_THEME[theme]) return;
    applyToDocument(preferences.language, theme);
    setAuthPreferences((prev) => ({ ...prev, theme }));
    if (user) {
      try {
        await API.savePreferences({ language: preferences.language, theme });
      } catch (error) {
        console.warn('[preferences] persist failed', error);
      }
    }
  }, [user, preferences.language, applyToDocument, setAuthPreferences]);

  const toggleTheme = useCallback(() => {
    setTheme(preferences.theme === 'dark' ? 'light' : 'dark');
  }, [preferences.theme, setTheme]);

  const toggleLanguage = useCallback(() => {
    setLanguage(preferences.language === 'ar' ? 'en' : 'ar');
  }, [preferences.language, setLanguage]);

  // Safety net: when the session turns anonymous, force defaults so the next
  // account never inherits the previous one's choices.
  useEffect(() => {
    if (status === 'anonymous') {
      applyToDocument('en', 'light');
    }
  }, [status, applyToDocument]);

  const value = useMemo(() => ({
    language: preferences.language,
    theme: preferences.theme,
    isRTL: preferences.language === 'ar',
    setLanguage,
    setTheme,
    toggleTheme,
    toggleLanguage
  }), [preferences, setLanguage, setTheme, toggleTheme, toggleLanguage]);

  return <PreferencesContext.Provider value={value}>{children}</PreferencesContext.Provider>;
}

export function usePreferences() {
  const ctx = useContext(PreferencesContext);
  if (!ctx) throw new Error('usePreferences must be used inside <PreferencesProvider>');
  return ctx;
}
