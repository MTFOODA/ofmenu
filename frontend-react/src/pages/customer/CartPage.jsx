import { useEffect, useState, useCallback } from 'react';
import { useNavigate, useSearchParams, Link, useLocation } from 'react-router-dom';
import { API } from '../../api/endpoints.js';
import { useI18n, T } from '../../context/I18nContext.jsx';
import { Loading, ErrorBox, EmptyState } from '../../components/states.jsx';

export default function CartPage() {
  const { t } = useI18n();
  const navigate = useNavigate();
  const [sp] = useSearchParams();
  const loc = useLocation();
  const rid = Number(sp.get('restaurant'));
  const bid = Number(sp.get('branch'));
  const resid = sp.get('resource') ? Number(sp.get('resource')) : null;
  // The menu page passes fully-configured cart lines; normalize to the shape
  // this page uses while PRESERVING the selected size, add-ons and note.
  const [cart, setCart] = useState((loc.state?.cart || []).map((e) => ({
    item_id: Number(e.item_id),
    item_name: e.item_name || e.name || '',
    price: Number(e.price) || 0,
    unit_price: Number(e.unit_price ?? e.price) || 0,
    quantity: Number(e.quantity || e.q || 1),
    size_id: e.size_id != null ? Number(e.size_id) : null,
    size_name: e.size_name || null,
    add_ons: (e.add_ons || []).map((a) => ({
      add_on_id: Number(a.add_on_id),
      name: a.name || '',
      price: Number(a.price || 0),
    })),
    note: e.note || null,
  })));
  const [menu, setMenu] = useState(null);
  const [err, setErr] = useState('');
  const [busy, setBusy] = useState(false);
  const [selRes, setSelRes] = useState(null);

  const load = useCallback(async () => {
    try { const d = await API.getBranchMenu(rid, bid); setMenu(d); if (resid) { try { const tr = await API.getTables(bid); const s = (tr.tables||[]).find((x) => Number(x.id) === resid); if (s) setSelRes(s); } catch {} } }
    catch (e) { setErr(e.message || t('shared.failed_load')); }
  }, [rid, bid, resid, t]);

  useEffect(() => { if (!rid || !bid) { setErr(t('customer.error.no_context')); return; } (async () => { try { const m = await API.me(); if (!m.user || m.user.user_type !== 'customer') { navigate('/login'); return; } await load(); } catch { navigate('/login'); } })(); }, [rid, bid, navigate, load, t]);

  // Each line already carries the unit price resolved on the menu page (size
  // price + add-on surcharges). Lines for items WITHOUT options fall back to
  // the live menu price. The server recomputes everything again on submit.
  const unitOf = (line) => {
    if (line.unit_price) return line.unit_price;
    if (!menu) return 0;
    for (const c of (menu.categories || [])) {
      const f = (c.items || []).find((i) => Number(i.id) === Number(line.item_id));
      if (f) return Number(f.price);
    }
    return 0;
  };
  // Lines are uniquely identified by item + chosen options, so the same item
  // can appear twice with different configurations.
  const keyOf = (line) => `${line.item_id}|${line.size_id || ''}|${(line.add_ons || []).map((a) => a.add_on_id).join(',')}`;
  const upd = (line, d) => setCart((p) => p.map((e) => {
    if (keyOf(e) !== keyOf(line)) return e;
    const q = e.quantity + d;
    return q <= 0 ? null : { ...e, quantity: q };
  }).filter(Boolean));
  const rem = (line) => setCart((p) => p.filter((e) => keyOf(e) !== keyOf(line)));
  const lines = cart.map((e) => ({ ...e, up: unitOf(e) }));
  const sub = lines.reduce((s, e) => s + e.up * e.quantity, 0);
  const vp = (menu && menu.vat_percentage) || 0; const va = sub * (vp / 100); const gt = sub + va;

  const confirm = async () => {
    if (!cart.length) return;
    if (!resid && !selRes) { setErr(t('customer.msg.select_resource')); return; }
    setBusy(true); setErr('');
    try {
      // Only IDs + the note are sent. No price, no total: the server resolves
      // every price from the database and recomputes the whole order.
      const p = {
        restaurant_id: rid,
        branch_id: bid,
        items: cart.map((e) => ({
          item_id: e.item_id,
          quantity: e.quantity,
          size_id: e.size_id,
          add_ons: (e.add_ons || []).map((a) => a.add_on_id),
          note: e.note,
        })),
      };
      if (resid) p.resource_id = resid; else if (selRes) p.resource_id = selRes.id;
      const r = await API.createOrder(p);
      const rp = r.order.resource_type ? `${r.order.resource_type} ${r.order.resource_number}` : '';
      navigate(`/customer/order-success?restaurant=${rid}&branch=${bid}&order=${r.order.id}&order_number=${r.order.order_number}&total=${r.order.total_after_vat}&resource=${encodeURIComponent(rp)}&resource_id=${r.order.resource_id||''}`);
    } catch (e) { setErr(e.message || t('customer.msg.failed_place_order')); setBusy(false); }
  };

  if (!rid || !bid) return <ErrorBox>{t('customer.error.no_context')}</ErrorBox>;

  return (
    <main className="menu-shell">
      <div className="page-header"><h1><T k="customer.title.cart" /></h1></div>
      {err ? <div style={{padding:'0 20px'}}><ErrorBox>{err}</ErrorBox></div> : null}
      <div className="menu-layout" style={{display:'grid',gridTemplateColumns:'1.6fr 0.8fr',gap:20,alignItems:'start'}}>
        <div className="cart-list">
          {!menu ? <Loading /> : null}
          {menu && cart.length === 0 ? <EmptyState><Link to={`/customer/menu?restaurant=${rid}&branch=${bid}${resid?`&resource=${resid}`:''}`}><T k="customer.btn.continue_shopping" /></Link></EmptyState> : null}
          {lines.map((e) => <div key={keyOf(e)} className="cart-line"><div className="cart-line-info"><strong>{e.item_name}</strong>{e.size_name ? <span>{e.size_name}</span> : null}{(e.add_ons || []).length > 0 ? <span>{(e.add_ons || []).map((a) => a.name).join('، ')}</span> : null}{e.note ? <span>{e.note}</span> : null}<span>{e.up} {t('shared.egp')}</span></div><div className="cart-line-qty"><button onClick={() => upd(e,-1)}>-</button><span>{e.quantity}</span><button onClick={() => upd(e,1)}>+</button></div><div className="cart-line-total">{(e.up*e.quantity).toFixed(2)} {t('shared.egp')}</div><button className="cart-remove" onClick={() => rem(e)}>×</button></div>)}
        </div>
        <aside className="cart-summary">
          {selRes ? <div className="totals-row"><span><T k="customer.label.table" /></span><strong>{(selRes.resource_type||'Table')} {selRes.resource_number}</strong></div> : null}
          <div className="totals-row"><span>{t('shared.vat')}</span><strong>{vp}%</strong></div>
          <div className="cart-totals">
            <div><span>{t('shared.subtotal')}:</span><span>{sub.toFixed(2)} {t('shared.egp')}</span></div>
            <div><span>{t('shared.vat')} ({vp}%):</span><span>{va.toFixed(2)} {t('shared.egp')}</span></div>
            <div className="cart-grand"><span>{t('shared.grand_total')}:</span><span>{gt.toFixed(2)} {t('shared.egp')}</span></div>
          </div>
          <button className="primary-btn" disabled={busy || !cart.length} onClick={confirm}>{busy ? t('shared.loading') : t('customer.btn.confirm_order')}</button>
        </aside>
      </div>
    </main>
  );
}
