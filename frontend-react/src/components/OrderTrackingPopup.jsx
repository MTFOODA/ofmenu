/**
 * src/components/OrderTrackingPopup.jsx
 * ---------------------------------------------------------------------------
 * Animated order-tracking popup for the CUSTOMER.
 *
 * Visual states (derived from the server-side order timing):
 *   STATE 1 — ORDER RECEIVED : order just placed / accepted
 *   STATE 2 — PREPARING      : exactly half of the estimated duration passes
 *   STATE 3 — READY / ON THE WAY : the estimated duration elapses
 *
 * The progress bar is driven by the ACTUAL timestamps (accepted_at +
 * preparation_minutes -> ready_at), NOT a hardcoded interval. This survives
 * browser refresh, inactive tabs, and device-clock pauses.
 *
 * The countdown timer is computed from the current time (Date.now()) against
 * the server-side `ready_at` timestamp — never a local `remaining_seconds`.
 *
 * Usage (when a customer order's `ready_at` is set):
 *   <OrderTrackingPopup order={order} />
 */

import { useEffect, useMemo, useRef, useState } from 'react';
import { useI18n } from '../context/I18nContext.jsx';
import '../styles/order-tracking.css';

const STATES = {
  received: { labelKey: 'customer.msg.order_received', icon: '📋', color: 'var(--success)' },
  preparing: { labelKey: 'customer.msg.order_preparing', icon: '🍳', color: 'var(--warning)' },
  ready: { labelKey: 'customer.msg.order_ready_on_way', icon: '🚚', color: 'var(--primary-orange)' },
};

const STAGE_EXPLANATIONS = {
  received: 'customer.msg.order_received_explanation',
  preparing: 'customer.msg.order_preparing_explanation',
  ready: 'customer.msg.order_ready_on_way_explanation',
};

/** Read the estimated total duration in minutes from order fields. */
function getEstimatedMinutes(order) {
  if (order?.preparation_minutes) return Math.max(1, Number(order.preparation_minutes));
  if (order?.ready_at && order?.accepted_at) {
    const ms = new Date(order.ready_at) - new Date(order.accepted_at);
    if (ms > 0) return Math.max(1, Math.ceil(ms / 60000));
  }
  if (order?.estimated_duration_minutes) return Math.max(1, Number(order.estimated_duration_minutes));
  return null;
}

/** Expected completion timestamp (server-side source of truth). */
function getReadyAt(order) {
  // ready_at is the authoritative expected-ready timestamp set by the restaurant.
  if (order?.ready_at) {
    const ts = new Date(order.ready_at).getTime();
    if (!Number.isNaN(ts)) return ts;
  }
  // Fallback: accepted_at + preparation_minutes
  if (order?.accepted_at && order?.preparation_minutes) {
    const accepted = new Date(order.accepted_at).getTime();
    const minutes = Math.max(1, Number(order.preparation_minutes));
    if (!Number.isNaN(accepted)) return accepted + minutes * 60000;
  }
  return null;
}

function getStartAt(order) {
  const candidate = order?.accepted_at || order?.requested_at || order?.created_at;
  if (!candidate) return null;
  const ts = new Date(candidate).getTime();
  return Number.isNaN(ts) ? null : ts;
}

function formatCountdown(totalMs) {
  if (totalMs < 0) return '00:00';
  const totalSeconds = Math.floor(totalMs / 1000);
  const m = Math.floor(totalSeconds / 60);
  const s = totalSeconds % 60;
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
}

/** Smooth ease-in-out curve for the progress bar. */
function easeProgress(raw) {
  const clamped = Math.min(1, Math.max(0, raw));
  return 0.5 - Math.cos(clamped * Math.PI) / 2;
}


export default function OrderTrackingPopup({ order, className = '' }) {
  const { t, isRTL } = useI18n();
  const containerRef = useRef(null);

  const [stage, setStage] = useState('received');
  const [progress, setProgress] = useState(0);
  const [countdownText, setCountdownText] = useState('--:--');

  const readyAt = useMemo(() => getReadyAt(order), [order]);
  const estimatedMinutes = useMemo(() => getEstimatedMinutes(order), [order]);
  const startAt = useMemo(() => getStartAt(order), [order]);

  // Derive initial stage from order status so refresh restores the same view.
  useEffect(() => {
    if (!order) return;
    const s = order.status || 'PENDING';
    if (s === 'READY' || s === 'COMPLETED' || s === 'CANCELLED') setStage('ready');
    else if (s === 'ACCEPTED' || s === 'PREPARING') setStage('preparing');
    else setStage('received');
  }, [order]);

  // Live tick: recompute progress + countdown every second from server timestamps.
  useEffect(() => {
    if (!readyAt || !startAt || !estimatedMinutes) {
      setCountdownText('--:--');
      return;
    }
    const totalMs = estimatedMinutes * 60000;
    const halfMs = totalMs / 2;

    const tick = () => {
      const now = Date.now();
      const elapsed = Math.max(0, now - startAt);
      const remaining = readyAt - now;

      // Countdown always derived from server-side ready_at.
      setCountdownText(formatCountdown(remaining));

      // Progress: smooth curve over the estimated window.
      const raw = Math.min(1, elapsed / totalMs);
      setProgress(easeProgress(raw));

      // Stage machine: half of the duration => PREPARING, full duration => READY.
      if (remaining <= 0) setStage('ready');
      else if (elapsed >= halfMs) setStage('preparing');
      else setStage('received');
    };

    tick();
    const id = setInterval(tick, 1000);
    return () => clearInterval(id);
  }, [readyAt, startAt, estimatedMinutes]);

  const stageInfo = STATES[stage] || STATES.received;
  const stageLabel = t(stageInfo.labelKey);
  const stageExplanation = t(STAGE_EXPLANATIONS[stage] || STAGE_EXPLANATIONS.received);
  const remainingMinutes = estimatedMinutes
    ? Math.max(0, Math.ceil((readyAt - Date.now()) / 60000))
    : null;

  if (!order) return null;

  return (
    <div
      ref={containerRef}
      className={`order-tracking ${className}`}
      dir={isRTL ? 'rtl' : 'ltr'}
      role="status"
      aria-live="polite"
    >
      {/* Header */}
      <div className="order-tracking-header">
        <span className="order-tracking-icon" aria-hidden="true">{stageInfo.icon}</span>
        <div className="order-tracking-heading">
          <h2 className="order-tracking-title">{stageLabel}</h2>
          <p className="order-tracking-sub">{stageExplanation}</p>
        </div>
      </div>

      {/* Progress bar (3 stages) */}
      <div className="order-tracking-progress-wrap">
        <div className="order-tracking-progress-track">
          <div
            className="order-tracking-progress-fill"
            style={{ width: `${Math.round(progress * 100)}%`, background: stageInfo.color }}
          />
          {/* Stage markers at 0% / 50% / 100% */}
          <span className={`stage-marker ${stage !== 'received' ? 'reached' : ''}`} style={{ left: '0%' }} />
          <span className={`stage-marker ${stage !== 'received' ? 'reached' : ''}`} style={{ left: '50%' }} />
          <span className={`stage-marker ${stage === 'ready' ? 'reached' : ''}`} style={{ left: '100%' }} />
        </div>
        <div className="order-tracking-progress-labels">
          {['received', 'preparing', 'ready'].map((key) => (
            <span
              key={key}
              className={`progress-label ${stage === key ? 'active' : ''}`}
              style={{ color: STATES[key].color }}
            >
              {t(STATES[key].labelKey)}
            </span>
          ))}
        </div>
      </div>

      {/* Countdown */}
      <div className="order-tracking-countdown">
        <span className="countdown-label">{t('customer.msg.estimated_time_remaining')}</span>
        <span className="countdown-value">{countdownText}</span>
        {remainingMinutes !== null && (
          <span className="countdown-minutes">
            {remainingMinutes} {t('customer.msg.minutes')}
          </span>
        )}
      </div>
    </div>
  );
}
