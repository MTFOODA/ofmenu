/**
 * src/components/Modal.jsx
 * ---------------------------------------------------------------------------
 * Reusable modal system styled with the EXISTING modal CSS (css/forms.css:
 * .modal / .modal-card / .modal-header / .modal-close / .modal-actions) —
 * one visual language, dark-mode and RTL support come from the same stylesheets.
 *
 * - Modal:          centered card + backdrop + × close button + ESC support.
 * - ConfirmDialog:  replaces the legacy window.confirm() calls.
 * - PromptDialog:   replaces the legacy window.prompt() (order acceptance
 *                   preparation-minutes input), with validation.
 * No browser alert()/prompt()/confirm() anywhere in the React app.
 */
import { useEffect, useState } from 'react';
import { useI18n } from '../context/I18nContext.jsx';
import { ErrorBox, SuccessBox } from './states.jsx';

const React = { useState, useEffect };

export default function Modal({ open, title, onClose, children, footer }) {
  const { t } = useI18n();

  useEffect(() => {
    if (!open) return undefined;
    const onKey = (e) => {
      if (e.key === 'Escape' && onClose) onClose();
    };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  if (!open) return null;
  return (
    <div
      className="modal"
      role="dialog"
      aria-modal="true"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget && onClose) onClose(); // backdrop click
      }}
    >
      <div className="modal-card">
        <div className="modal-header">
          <h2>{title}</h2>
          <button
            type="button"
            className="modal-close"
            aria-label={t('shared.cancel')}
            onClick={onClose}
          >
            ×
          </button>
        </div>
        {children}
        {footer ? <div className="modal-actions">{footer}</div> : null}
      </div>
    </div>
  );
}

export function ConfirmDialog({ open, title, message, confirmLabel, danger = true, busy, onConfirm, onCancel }) {
  const { t } = useI18n();
  return (
    <Modal
      open={open}
      title={title || t('shared.error')}
      onClose={busy ? undefined : onCancel}
    >
      <p style={{ margin: '0 0 18px' }}>{message}</p>
      {null}
      <div className="modal-actions">
        <button type="button" className="secondary-action" disabled={busy} onClick={onCancel}>
          {t('shared.cancel')}
        </button>
        <button
          type="button"
          className={danger ? 'btn btn-danger' : 'primary-btn'}
          disabled={busy}
          onClick={onConfirm}
        >
          {busy ? t('shared.loading') : (confirmLabel || t('shared.delete'))}
        </button>
      </div>
    </Modal>
  );
}

export function PromptDialog({
  open, title, label, hint, placeholder, confirmLabel,
  validate, onConfirm, onCancel
}) {
  const { t } = useI18n();
  const [value, setValue] = React.useState('');
  const [error, setError] = React.useState('');
  const [busy, setBusy] = React.useState(false);

  useEffect(() => {
    if (open) { setValue(''); setError(''); setBusy(false); }
  }, [open]);

  const submit = async () => {
    const validation = validate ? validate(value) : null;
    if (validation) { setError(validation); return; }
    setBusy(true);
    setError('');
    try {
      await onConfirm(value.trim());
    } catch (e) {
      setError(e.message || t('shared.error'));
      setBusy(false);
    }
  };

  return (
    <Modal open={open} title={title} onClose={busy ? undefined : onCancel}>
      <div className="field full">
        <label className="field-label" htmlFor="promptInput">{label}</label>
        <input
          id="promptInput"
          type="number"
          inputMode="numeric"
          placeholder={placeholder}
          value={value}
          disabled={busy}
          onChange={(e) => setValue(e.target.value)}
          onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); submit(); } }}
        />
        {hint ? <small className="text-muted">{hint}</small> : null}
        {error ? <ErrorBox>{error}</ErrorBox> : null}
      </div>
      <div className="modal-actions">
        <button type="button" className="secondary-action" disabled={busy} onClick={onCancel}>
          {t('shared.cancel')}
        </button>
        <button type="button" className="primary-btn" disabled={busy} onClick={submit}>
          {busy ? t('shared.loading') : (confirmLabel || t('shared.save'))}
        </button>
      </div>
    </Modal>
  );
}

/** Small inline flash message used by management pages (kept dependency-free). */
export function Flash({ message, type }) {
  if (!message) return null;
  return type === 'success' ? <SuccessBox>{message}</SuccessBox> : <ErrorBox>{message}</ErrorBox>;
}
