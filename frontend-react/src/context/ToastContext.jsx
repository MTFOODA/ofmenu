/**
 * src/context/ToastContext.jsx
 * ---------------------------------------------------------------------------
 * Global toast notification provider.  Every page calls
 * `useToast()` to get `showToast(...)` — there is ONE toast implementation
 * shared across the entire application (no page-specific notification code).
 *
 * The provider must wrap the application (typically in App.jsx or the
 * I18nProvider wrapper).
 */

import { createContext, useCallback, useContext, useMemo, useState } from 'react';
import { useI18n } from './I18nContext.jsx';
import Toast from '../components/Toast.jsx';

const ToastContext = createContext(null);

export function ToastProvider({ children }) {
  const { t, isRTL } = useI18n();
  const [toasts, setToasts] = useState([]);

  const dismiss = useCallback((id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const showToast = useCallback(
    (message, translationKey, type = 'info', duration = 4500) => {
      const id = Date.now() + Math.random();
      setToasts((prev) => [...prev, { id, message, translationKey, type, duration }]);
      // Auto-remove after the toast animates out
      setTimeout(() => dismiss(id), duration + 500);
    },
    [dismiss]
  );

  const value = useMemo(
    () => ({ showToast, dismiss, toasts, isRTL }),
    [showToast, dismiss, toasts, isRTL]
  );

  return (
    <ToastContext.Provider value={value}>
      {children}
      {/* Toast stack — renders above all content, bottom-right */}
      <div className={isRTL ? 'toast-stack toast-stack-rtl' : 'toast-stack'}>
        {toasts.map((toast) => (
          <Toast
            key={toast.id}
            message={toast.translationKey ? t(toast.translationKey) : toast.message}
            type={toast.type}
            duration={toast.duration}
          />
        ))}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast() {
  const ctx = useContext(ToastContext);
  if (!ctx) throw new Error('useToast must be used inside <ToastProvider>');
  return ctx;
}
