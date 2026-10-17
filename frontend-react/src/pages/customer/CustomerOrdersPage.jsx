import { useEffect, useState, useCallback } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { API } from '../../api/endpoints.js';
import { useI18n, T } from '../../context/I18nContext.jsx';
import { Loading, ErrorBox, EmptyState } from '../../components/states.jsx';
import OrderTrackingPopup from '../../components/OrderTrackingPopup.jsx';
import { usePolling } from '../../hooks/usePolling.js';

const STATUS_KEYS = { PENDING: 'shared.pending', ACCEPTED: 'shared.accepted', PREPARING: 'shared.preparing', READY: 'shared.ready', COMPLETED: 'shared.completed', CANCELLED: 'shared.cancelled' };

const statusStage = (s) => { if (s === 'PENDING') return 'red'; if (s === 'ACCEPTED' || s === 'PREPARING') return 'blue'; return 'green'; };

const fmtDt = (iso) => { if (!iso) return null; try { return new Date(iso).toLocaleString('en-US', { hour: '2-digit', minute: '2-digit', hour12: true, month: 'short', day: 'numeric' }); } catch { return null; } };

const remaining = (iso) => { if (!iso) return null; const diff = new Date(iso) - Date.now(); if (diff <= 0) return null; const m = Math.ceil(diff / 60000); if (m >= 60) { const h = Math.floor(m / 60); const r = m % 60; return r ? `~${h}h ${r}m` : `~${h}h`; } return `~${m} min`; };

const resLabel = (o) => { if (o.resource_type && o.resource_number != null) return `${o.resource_type} ${o.resource_number}`; return o.table_number || '—'; };

export default function CustomerOrdersPage() {
  const { t } = useI18n();
  const navigate = useNavigate();
  const [orders, setOrders] = useState(null);
  const [err, setErr] = useState('');

  const load = useCallback(async () => {
    try {
      const me = await API.me();
      if (!me.user || me.user.user_type !== 'customer') { setErr(t('customer.error.not_customer')); return; }
      const res = await API.customerHistory();
      setOrders((res && res.orders) || []);
      setErr('');
    } catch (e) { if (e.status === 401) { navigate('/login'); return; } setErr(e.message || t('shared.failed_load')); setOrders([]); }
  }, [navigate, t]);

  useEffect(() => { load(); }, [load]);
  usePolling(load, 10000, true);

  return (
    <main className="menu-shell">
      <div className="page-header"><h1><T k="customer.title.orders" /></h1></div>
      {err ? <ErrorBox>{err}</ErrorBox> : null}
      {!orders && !err ? <Loading /> : null}
      {orders && orders.length === 0 && !err ? <EmptyState><p><T k="customer.empty.no_orders" /></p><Link to="/customer"><T k="customer.btn.browse_restaurants" /></Link></EmptyState> : null}
      <div className="order-list">
        {orders ? orders.map((o) => {
          const stage = statusStage(o.status);
          // Active orders get the animated tracking popup (progress + countdown);
          // terminal orders keep the static status summary.
          const isActive = o.status === 'PENDING' || o.status === 'ACCEPTED' || o.status === 'PREPARING';
          let content = '';
          if (o.status === 'READY' || o.status === 'COMPLETED') content = `<div class="wait-title">${t('customer.status.already_done')}</div><div class="wait-sub">${t('customer.status.not_delivered')}</div>`;
          else if (o.status === 'CANCELLED') content = `<div class="wait-sub">${t(STATUS_KEYS[o.status] || o.status)}</div>`;
          return (
            <article key={o.id} className={`order-card ${stage}`}>
              <div className="order-meta"><strong>#{o.order_number || o.id}</strong><span className={`status-pill ${o.status}`}>{t(STATUS_KEYS[o.status] || o.status)}</span></div>
              <div className="status-cycle">
                <div className={`status-dot ${stage}`} style={{ width: 80, height: 80, borderRadius: '50%', display: 'flex', alignItems: 'center', justifyContent: 'center', color: '#fff', fontSize: 26, marginBottom: 12, background: stage === 'red' ? '#e11d48' : stage === 'blue' ? '#2563eb' : '#16a34a' }} title={t(STATUS_KEYS[o.status])}>{stage === 'green' ? '✓' : ''}</div>
                {isActive
                  ? <OrderTrackingPopup order={o} className="order-card-tracking" />
                  : <div dangerouslySetInnerHTML={{ __html: content }} />}
              </div>
              <div className="order-body">
                <p><strong>{t('customer.label.table')}:</strong> {resLabel(o)}</p>
                <p><strong>{t('shared.requested')}:</strong> {fmtDt(o.requested_at)}</p>
                {o.preparation_minutes ? <p><strong>{t('customer.label.preparation')}:</strong> {o.preparation_minutes} min</p> : null}
                {o.ready_at ? <p><strong>{t('shared.ready_at')}:</strong> {fmtDt(o.ready_at)}</p> : null}
                {o.completed_at ? <p><strong>{t('shared.completed')}:</strong> {fmtDt(o.completed_at)}</p> : null}
                <div className="order-items-box">{(o.items||[]).map((i) => <div key={i.id} className="order-item-line">{i.quantity}× {i.item_name} @ {i.item_price} {t('shared.egp')}</div>)}</div>
                <p><strong>{t('shared.subtotal')}:</strong> {Number(o.subtotal_before_vat).toFixed(2)} {t('shared.egp')}</p>
                <p><strong>{t('shared.vat')}:</strong> {Number(o.vat_amount).toFixed(2)} {t('shared.egp')}</p>
                <p><strong>{t('shared.grand_total')}:</strong> {Number(o.total_after_vat).toFixed(2)} {t('shared.egp')}</p>
              </div>
            </article>
          );
        }) : null}
      </div>
    </main>
  );
}
