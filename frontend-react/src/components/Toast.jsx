/**
 * src/components/Toast.jsx
 * ---------------------------------------------------------------------------
 * Reusable global toast notification component.
 *
 * - One visual system used by every page (admin / restaurant / branch / customer)
 * - Animated entrance (fade + slide) and animated icons per severity
 * - Auto-dismiss after a configured duration (default 4.5s)
 * - Manual dismiss (× button) always available
 * - Supports: success | error | warning | info
 * - RTL-safe: uses the existing I18nContext (isRTL) and the app's theme tokens
 * - Does NOT block the page — it floats above the content
 *
 * Usage (outside of components):
 *   const { showToast } = useToast();
 *   // success
 *   showToast('Success!', 'shared.saved');
 *   // error
 *   showToast(err.message, 'shared.error', 'error');
 */

import { useCallback, useEffect, useContext, useMemo, useState } from 'react';
import { useI18n } from '../context/I18nContext.jsx';
import '../styles/toast.css';

const TOAST_STYLES = {
  success: {
    icon: '✓',
    color: 'var(--success)',
    iconColor: '#FFFFFF',
    bg: 'rgba(92, 138, 61, 0.12)',
    border: 'var(--success)',
  },
  error: {
    icon: '✕',
    color: 'var(--danger)',
    iconColor: '#FFFFFF',
    bg: 'rgba(201, 76, 76, 0.12)',
    border: 'var(--danger)',
  },
  warning: {
    icon: '!',
    color: 'var(--warning)',
    iconColor: '#FFFFFF',
    bg: 'rgba(211, 152, 65, 0.12)',
    border: 'var(--warning)',
  },
  info: {
    icon: 'i',
    color: 'var(--primary-orange)',
    iconColor: '#FFFFFF',
    bg: 'rgba(230, 126, 34, 0.12)',
    border: 'var(--primary-orange)',
  },
};

const ICON_ANIMATIONS = {
  success: 'toast-icon-bounce',
  error: 'toast-icon-shake',
  warning: 'toast-icon-pulse',
  info: 'toast-icon-fade',
};

const DEFAULT_DURATION = 4500;

export default function Toast({ message, type = 'info', duration = DEFAULT_DURATION }) {
  const { t, isRTL } = useI18n();
  const [visible, setVisible] = useState(true);
  const [delayedHide, setDelayedHide] = useState(false);

  const style = TOAST_STYLES[type] || TOAST_STYLES.info;
  const animation = ICON_ANIMATIONS[type] || ICON_ANIMATIONS.info;

  const handleClose = useCallback(() => {
    setVisible(false);
    setTimeout(() => setDelayedHide(true), 300);
  }, []);

  // Auto-dismiss
  useEffect(() => {
    if (duration <= 0) {
      setTimeout(() => setVisible(false), 100);
      return;
    }
    const id = setTimeout(() => {
      setVisible(false);
      setTimeout(() => setDelayedHide(true), 300);
    }, duration);
    return () => clearTimeout(id);
  }, [duration]);

  const icon = (
    <span
      className={`toast-icon ${animation} ${visible ? '' : 'toast-icon-hidden'}`}
      style={{
        color: style.iconColor,
        textShadow: `0 0 8px ${style.iconColor}44`,
      }}
      aria-hidden="true"
    >
      {style.icon}
    </span>
  );

  const messageText = message || t('shared.error');

  return (
    <div
      className={`toast toast-${type} ${visible ? 'toast-visible' : 'toast-hidden'} ${isRTL ? 'toast-rtl' : ''}`}
      role="alert"
      aria-live="assertive"
      style={{ borderColor: style.border }}
    >
      <div className="toast-body">
        {icon}
        <span className="toast-message">{messageText}</span>
      </div>
      <button
        type="button"
        className="toast-close"
        aria-label={t('shared.close')}
        onClick={handleClose}
      >
        ×
      </button>
    </div>
  );
}
