import { useEffect, useState } from 'react';
import { useSearchParams, Link } from 'react-router-dom';
import { useI18n, T } from '../../context/I18nContext.jsx';
import { API } from '../../api/endpoints.js';

export default function OrderSuccessPage() {
  const { t } = useI18n();
  const [sp] = useSearchParams();
  const orderNumber = sp.get('order_number') || sp.get('order') || '—';
  const total = sp.get('total') || '0';
  const resource = sp.get('resource') || '';
  const rid = sp.get('restaurant');
  const bid = sp.get('branch');
  const resid = sp.get('resource_id') || sp.get('resource');
  const [menuUrl, setMenuUrl] = useState(`/customer/menu?restaurant=${rid || ''}&branch=${bid || ''}${resid ? `&resource=${resid}` : ''}`);

  useEffect(() => {
    if (!rid || !bid) {
      (async () => {
        try { const r = await API.customerActiveSession(); if (r && r.active && r.session) { const s = r.session; const resId = s.resource_id || (s.resource && s.resource.id); setMenuUrl(`/customer/menu?restaurant=${s.restaurant_id}&branch=${s.branch_id}${resId ? `&resource=${resId}` : ''}`); } } catch {}
      })();
    }
  }, [rid, bid]);

  return (
    <main className="menu-shell" style={{ display: 'grid', placeItems: 'center', minHeight: '80vh' }}>
      <div className="form-shell" style={{ maxWidth: 560, textAlign: 'center' }}>
        <h1><T k="customer.title.order_confirmed" /></h1>
        <p>{t('customer.msg.order_number')} #{orderNumber}</p>
        {resource ? <p className="success-resource">{t('customer.msg.your_table')}: {decodeURIComponent(resource)}</p> : null}
        <p>{t('customer.msg.total_label')}: {total} {t('shared.egp')}</p>
        <p><T k="customer.msg.thank_you" /></p>
        <Link className="primary-btn" to={menuUrl}><T k="customer.btn.back_to_menu" /></Link>
        <Link className="secondary-action" to="/customer/orders" style={{ marginLeft: 12 }}><T k="customer.btn.track_order" /></Link>
      </div>
    </main>
  );
}
