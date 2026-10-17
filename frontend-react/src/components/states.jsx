/**
 * src/components/states.jsx
 * Small state components matching the legacy CSS classes exactly
 * (loading-state/spinner, error-box, success-box, empty-state).
 */
import { T } from '../context/I18nContext.jsx';

export function Loading({ labelKey = 'shared.loading' }) {
  return (
    <div className="loading-state">
      <span className="spinner" /> <T k={labelKey} />
    </div>
  );
}

export function ErrorBox({ children }) {
  return <div className="error-box" aria-live="polite">{children}</div>;
}

export function SuccessBox({ children }) {
  return <div className="success-box" aria-live="polite">{children}</div>;
}

export function EmptyState({ children }) {
  return <div className="empty-state">{children}</div>;
}
