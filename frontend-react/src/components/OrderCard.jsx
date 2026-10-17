/**
 * src/components/OrderCard.jsx
 * ---------------------------------------------------------------------------
 * React port of the legacy order card (orders/orders-shared.js
 * renderOrderCard + handleAction). One card component used by:
 *   • the combined Restaurant Orders page (PRIMARY_USER)
 *   • the Branch Dashboard status sections (BRANCH_USER)
 *
 * Status vocabulary is EXACTLY the backend's:
 *   PENDING → ACCEPTED → PREPARING → READY → COMPLETED  (+ CANCELLED)
 * Actions use the real endpoints:
 *   POST /orders/<id>/status  { status, preparation_minutes? }
 *   POST /orders/<id>/complete (atomic: completes + frees resource)
 * The legacy prompt()/alert()/confirm() flows are replaced by the shared
 * Modal components (same behaviour, professional UI).
 */
import { useState } from 'react';
import { API } from '../api/endpoints.js';
import { useI18n } from '../context/I18nContext.jsx';
import { ConfirmDialog, PromptDialog } from './Modal.jsx';
import { StatusBadge } from './ui.jsx';

export const IN_PROGRESS_STATUSES = ['ACCEPTED', 'PREPARING', 'READY'];

const STATUS_KEYS = {
  PENDING: 'shared.pending',
  ACCEPTED: 'shared.accepted',
  PREPARING: 'shared.preparing',
  READY: 'shared.ready',
  COMPLETED: 'shared.completed',
  CANCELLED: 'shared.cancelled'
};

export function formatOrderDateTime(iso, lang) {
  if (!iso) return null;
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return null;
  const locale = lang === 'ar' ? 'ar-EG' : 'en-US';
  try {
    return d.toLocaleString(locale, {
      hour: '2-digit', minute: '2-digit', hour12: true,
      month: 'short', day: 'numeric'
    });
  } catch {
    return iso;
  }
}

export function resourceLabelFor(order) {
  if (order.resource_type && order.resource_number !== null && order.resource_number !== undefined) {
    return `${order.resource_type} ${order.resource_number}`;
  }
  return order.table_number || '—';
}

export default function OrderCard({ order, highlight = false, onChanged }) {
  const { t, biz, language } = useI18n();
  const [expanded, setExpanded] = useState(false);
  const [acceptOpen, setAcceptOpen] = useState(false);
  const [confirm, setConfirm] = useState(null); // { kind: 'CANCELLED' | 'COMPLETE' }
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const items = order.items || [];
  const readyTime = formatOrderDateTime(order.ready_at, language);
  const completedTime = formatOrderDateTime(order.completed_at, language);

  const runStatusUpdate = async (payload) => {
    setBusy(true);
    setError('');
    try {
      await API.updateOrderStatus(order.id, payload);
      setBusy(false);
      if (onChanged) onChanged();
    } catch (e) {
      setBusy(false);
      setError(e.message || t('shared.error'));
    }
  };

  const runComplete = async () => {
    setBusy(true);
    setError('');
    try {
      await API.completeOrder(order.id);
      setBusy(false);
      setConfirm(null);
      if (onChanged) onChanged();
    } catch (e) {
      setBusy(false);
      setConfirm(null);
      setError(e.message || t('shared.failed_complete_order'));
    }
  };

  const accept = async (minutes) => {
    const n = parseInt(minutes, 10);
    if (Number.isNaN(n) || n <= 0 || n > 1440) {
      throw new Error(t('react.prep_minutes_invalid'));
    }
    await API.updateOrderStatus(order.id, { status: 'ACCEPTED', preparation_minutes: n });
    setAcceptOpen(false);
    if (onChanged) onChanged();
  };

  return (
    <article className={`order-card${highlight ? ' order-card-highlight' : ''}`} data-order-card={order.id}>
      <div className="order-meta">
        <strong>#{order.order_number || order.id}</strong>
        <StatusBadge status={order.status} />
      </div>
      <div className="order-summary">
        <p><strong>{t('shared.table_chair')}:</strong> {resourceLabelFor(order)}</p>
        <p><strong>{t('shared.customer')}:</strong> {order.customer_name || `#${order.customer_id}`}</p>
        <p><strong>{t('shared.status')}:</strong> {t(STATUS_KEYS[order.status] || order.status)}</p>
      </div>
      <div className={`order-details${expanded ? ' expanded' : ''}`}>
        <p><strong>{t('shared.branch_id')}:</strong> {order.branch_id}</p>
        <p><strong>{t('shared.requested')}:</strong> {formatOrderDateTime(order.requested_at, language)}</p>
        {readyTime ? <p><strong>{t('shared.ready_at')}:</strong> {readyTime}</p> : null}
        {completedTime ? <p><strong>{t('shared.completed_at')}:</strong> {completedTime}</p> : null}
        <div className="order-items-box">
          {items.map((item) => (
            <div key={item.id} className="order-item-line">
              {item.quantity}× {item.item_name} @ {item.item_price} {t('shared.egp')}
              {/* Phase 8: the size, add-ons and note come from the order-time
                  SNAPSHOTS, so this historical line always shows exactly what
                  was ordered and charged. */}
              {item.size_name ? (
                <div className="order-item-option">
                  {t('opt.choose_size')}: <strong>{biz(item, 'size_name')}</strong>
                  {item.size_price != null ? ` (${item.size_price} ${t('shared.egp')})` : ''}
                </div>
              ) : null}
              {(item.add_ons || []).length > 0 ? (
                <div className="order-item-option">
                  {t('opt.add_ons')}:{' '}
                  {(item.add_ons || []).map((a, i) => (
                    <span key={a.id ?? i}>
                      {i > 0 ? '، ' : ''}
                      {biz(a, 'name')} (+{a.price} {t('shared.egp')})
                    </span>
                  ))}
                </div>
              ) : null}
              {item.customer_note ? (
                <div className="order-item-option">
                  {t('opt.comment')}: {item.customer_note}
                </div>
              ) : null}
            </div>
          ))}
        </div>
        <p><strong>{t('shared.subtotal')}:</strong> {Number(order.subtotal_before_vat).toFixed(2)} {t('shared.egp')}</p>
        <p><strong>{t('shared.vat')} ({order.vat_percentage}%):</strong> {Number(order.vat_amount).toFixed(2)} {t('shared.egp')}</p>
        <p><strong>{t('shared.grand_total')}:</strong> {Number(order.total_after_vat).toFixed(2)} {t('shared.egp')}</p>
      </div>
      <div className="order-actions">
        <button type="button" className="order-details-toggle" onClick={() => setExpanded((v) => !v)}>
          {t('shared.view_details')} {expanded ? '▾' : '▸'}
        </button>
        {order.status === 'PENDING' ? (
          <>
            <button type="button" className="action-btn accept-btn" disabled={busy}
              onClick={() => setAcceptOpen(true)}>
              {t('shared.accept_order')}
            </button>
            <button type="button" className="action-btn reject-btn" disabled={busy}
              onClick={() => setConfirm({ kind: 'CANCELLED' })}>
              {t('shared.cancel_order')}
            </button>
          </>
        ) : null}
        {order.status === 'ACCEPTED' ? (
          <button type="button" className="action-btn prepare-btn" disabled={busy}
            onClick={() => runStatusUpdate({ status: 'PREPARING' })}>
            {t('shared.start_preparing')}
          </button>
        ) : null}
        {order.status === 'PREPARING' ? (
          <button type="button" className="action-btn ready-btn" disabled={busy}
            onClick={() => runStatusUpdate({ status: 'READY' })}>
            {t('shared.mark_ready')}
          </button>
        ) : null}
        {IN_PROGRESS_STATUSES.includes(order.status) ? (
          <button type="button" className="action-btn complete-btn" disabled={busy}
            onClick={() => setConfirm({ kind: 'COMPLETE' })}>
            {t('shared.complete_order')}
          </button>
        ) : null}
      </div>
      {error ? <div className="error-box" aria-live="polite">{error}</div> : null}

      <PromptDialog
        open={acceptOpen}
        title={t('shared.accept_order')}
        label={t('react.prep_minutes_label')}
        hint={t('react.prep_minutes_hint')}
        placeholder="15"
        confirmLabel={t('shared.accept_order')}
        validate={(v) => {
          const n = parseInt(v, 10);
          return Number.isNaN(n) || n <= 0 || n > 1440 ? t('react.prep_minutes_invalid') : null;
        }}
        onConfirm={accept}
        onCancel={() => setAcceptOpen(false)}
      />

      <ConfirmDialog
        open={!!confirm}
        title={confirm?.kind === 'COMPLETE' ? t('shared.complete_order') : t('shared.cancel_order')}
        message={confirm?.kind === 'COMPLETE' ? t('react.confirm_complete_order') : t('react.confirm_cancel_order')}
        confirmLabel={confirm?.kind === 'COMPLETE' ? t('shared.complete_order') : t('shared.cancel_order')}
        busy={busy}
        onConfirm={() => (confirm?.kind === 'COMPLETE' ? runComplete() : runStatusUpdate({ status: 'CANCELLED' }))}
        onCancel={() => setConfirm(null)}
      />
    </article>
  );

};

