/**
 * src/context/AuthContext.jsx
 * ---------------------------------------------------------------------------
 * Authentication state backed ENTIRELY by the Flask session cookie.
 * - Session check  → GET /auth/me
 * - Login          → POST /auth/login (unified endpoint for ALL account types)
 * - Logout         → POST /auth/logout
 * Nothing is stored in localStorage/sessionStorage — refreshing the page simply
 * re-validates the session cookie against the backend, exactly like the legacy
 * frontend does.
 */
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { API } from '../api/endpoints.js';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [status, setStatus] = useState('checking'); // checking | authenticated | anonymous
  const [preferences, setPreferences] = useState({ language: 'en', theme: 'light' });

  const refresh = useCallback(async () => {
    try {
      const me = await API.me();
      if (me && me.user) {
        setUser(me.user);
        setPreferences({
          language: (me.preferences && me.preferences.language) || 'en',
          theme: (me.preferences && me.preferences.theme) || 'light'
        });
        setStatus('authenticated');
        return me;
      }
      setUser(null);
      setStatus('anonymous');
      return null;
    } catch {
      setUser(null);
      setStatus('anonymous');
      return null;
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  /**
   * Unified login. Returns the raw API result so the caller can honour the
   * server-provided `redirect` (the backend is the single source of truth for
   * role routing — no client-side endpoint probing, exactly like the legacy app).
   */
  const login = useCallback(async (username, password) => {
    const result = await API.login(username, password);
    if (result && result.ok && result.user) {
      setUser(result.user);
      if (result.preferences) {
        setPreferences({
          language: result.preferences.language || 'en',
          theme: result.preferences.theme || 'light'
        });
      }
      setStatus('authenticated');
    }
    return result;
  }, []);

  const logout = useCallback(async () => {
    try {
      await API.logout();
    } catch {
      // Ignore network/HTTP errors — always clear local state and redirect.
    }
    // Reset in-memory state so the NEXT account never inherits this account's
    // language/theme choices (per-user preferences live on the server).
    setUser(null);
    setPreferences({ language: 'en', theme: 'light' });
    setStatus('anonymous');
  }, []);

  const value = useMemo(() => ({
    user,
    status,
    preferences,
    isAuthenticated: status === 'authenticated',
    isAdmin: user?.user_type === 'admin',
    isPrimaryUser: user?.user_type === 'restaurant_user' && user?.role === 'PRIMARY_USER',
    isBranchUser: user?.user_type === 'restaurant_user' && user?.role === 'BRANCH_USER',
    isCustomer: user?.user_type === 'customer',
    login,
    logout,
    refresh,
    setUser,
    setPreferences,
    setStatus
  }), [user, status, preferences, login, logout, refresh]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside <AuthProvider>');
  return ctx;
}
