import { useEffect, useState, useCallback } from 'react';
import { useNavigate, useSearchParams, Link } from 'react-router-dom';
import { API } from '../../api/endpoints.js';
import { useI18n, T } from '../../context/I18nContext.jsx';
import { Loading, ErrorBox, EmptyState } from '../../components/states.jsx';
import Modal from '../../components/Modal.jsx';

/**
 * Customer item-customisation modal: pick a size, pick add-ons, write a note.
 *
 * Every value shown here comes from the DB (bilingual *_ar / *_en columns via
 * biz()) and is re-validated and re-priced by the server when the order is
 * created — the totals displayed here are only a preview.
 */
function ItemOptionsModal({ item, onClose, onAdd }) {
  const { t, biz, tf } = useI18n();
  const [sizeId, setSizeId] = useState(null);
  const [picked, setPicked] = useState([]);
  const [note, setNote] = useState('');
  const [error, setError] = useState('');

  const sizes = item?.sizes || [];
  const addOns = item?.add_ons || [];
  const min = Number(item?.min_addons || 0);
  const max = item?.max_addons == null ? null : Number(item.max_addons);
  const canAddOns = addOns.length > 0 && max !== 0;

  const chosenSize = sizes.find((s) => Number(s.size_id) === Number(sizeId)) || null;
  const unitPrice = chosenSize ? Number(chosenSize.price) : Number(item?.price || 0);
  const addOnsTotal = addOns
    .filter((a) => picked.includes(Number(a.add_on_id)))
    .reduce((sum, a) => sum + Number(a.price || 0), 0);
  const lineTotal = unitPrice + addOnsTotal;

  const toggle = (addOnId) => {
    setError('');
    const id = Number(addOnId);
    if (picked.includes(id)) {
      setPicked(picked.filter((p) => p !== id));
      return;
    }
    if (max != null && picked.length >= max) {
      setError(tf('opt.max_selections_reached', [max]));
      return;
    }
    setPicked([...picked, id]);
  };

  const confirm = () => {
    if (sizes.length > 0 && !sizeId) {
      setError(t('opt.choose_size'));
      return;
    }
    if (picked.length < min) {
      setError(tf('opt.min_selections_required', [min]));
      return;
    }
    onAdd({
      item_id: item.id,
      item_name: biz(item, 'item_name'),
      size_id: sizeId ? Number(sizeId) : null,
      size_name: chosenSize ? biz(chosenSize, 'name') : null,
      add_ons: picked.map((id) => {
        const a = addOns.find((x) => Number(x.add_on_id) === id);
        return { add_on_id: id, name: a ? biz(a, 'name') : '', price: a ? Number(a.price || 0) : 0 };
      }),
      note: note.trim() || null,
      // Preview unit price (size price when chosen, else the item price).
      unit_price: lineTotal,
    });
  };

  return (
    <Modal open={!!item} title={item ? biz(item, 'item_name') : ''} onClose={onClose}>
      <div className="form-grid">
        {sizes.length > 0 ? (
          <div className="field full">
            <label htmlFor="custSize">{t('opt.choose_size')}</label>
            <select
              id="custSize"
              value={sizeId ?? ''}
              onChange={(e) => { setSizeId(e.target.value ? Number(e.target.value) : null); setError(''); }}
            >
              <option value="">—</option>
              {sizes.map((s) => (
                <option key={s.size_id} value={s.size_id}>
                  {biz(s, 'name')} — {Number(s.price)} {t('shared.egp')}
                </option>
              ))}
            </select>
          </div>
        ) : null}

        {canAddOns ? (
          <div className="field full">
            <label>
              {max != null && max > 0
                ? tf('opt.select_up_to', [max])
                : t('opt.optional_addons')}
            </label>
            {addOns.map((a) => (
              <label className="toggle-row" key={a.add_on_id}>
                <input
                  type="checkbox"
                  checked={picked.includes(Number(a.add_on_id))}
                  onChange={() => toggle(a.add_on_id)}
                />
                <span>
                  {biz(a, 'name')}
                  {' '}
                  <span className="price-tag">+{Number(a.price || 0)} {t('shared.egp')}</span>
                </span>
              </label>
            ))}
          </div>
        ) : null}

        {item?.allow_customer_note ? (
          <div className="field full">
            <label htmlFor="custNote">{t('opt.comment')}</label>
            <textarea
              id="custNote"
              rows={2}
              maxLength={500}
              placeholder={t('opt.note_placeholder')}
              value={note}
              onChange={(e) => setNote(e.target.value)}
            />
          </div>
        ) : null}

        <div className="field full">
          <strong>
            {lineTotal.toFixed(2)} {t('shared.egp')}
          </strong>
        </div>

        {error ? <div className="field full"><ErrorBox>{error}</ErrorBox></div> : null}

        <div className="field full">
          <div className="modal-actions">
            <button type="button" className="secondary-action" onClick={onClose}>
              {t('shared.cancel')}
            </button>
            <button type="button" className="primary-btn" onClick={confirm}>
              {t('customer.btn.add_to_order')}
            </button>
          </div>
        </div>
      </div>
    </Modal>
  );
}


export default function CustomerMenuPage() {
  const { t, biz } = useI18n();
  const navigate = useNavigate();
  const [sp] = useSearchParams();
  const [menu, setMenu] = useState(null);
  const [cat, setCat] = useState('All');
  const [search, setSearch] = useState('');
  const [error, setError] = useState('');
  const [resLabel, setResLabel] = useState(null);
  const [cart, setCart] = useState([]);
  const [customising, setCustomising] = useState(null); // item being configured
  const rid = Number(sp.get('restaurant'));
  const bid = Number(sp.get('branch'));
  const resid = sp.get('resource') ? Number(sp.get('resource')) : null;

  const load = useCallback(async () => {
    try {
      const d = await API.getBranchMenu(rid, bid); setMenu(d);
      if (resid) { try { const tr = await API.getTables(bid); const s = (tr.tables || []).find((x) => Number(x.id) === resid); if (s) setResLabel(`${(s.resource_type||'Table')} ${s.resource_number}`); } catch {} }
    } catch (e) { setError(e.message || t('shared.failed_load')); setMenu(null); }
  }, [rid, bid, resid, t]);

  useEffect(() => { if (!rid || !bid) { setError(t('customer.error.no_context')); return; } (async () => { try { const m = await API.me(); if (!m.user || m.user.user_type !== 'customer') { navigate('/login'); return; } await load(); } catch { navigate('/login'); } })(); }, [rid, bid, navigate, load, t]);

  if (!rid || !bid) return <ErrorBox>{t('customer.error.no_context')}</ErrorBox>;

  const items = []; if (menu && menu.categories) menu.categories.forEach((c) => (c.items||[]).forEach((i) => items.push({...i, catId: c.id, cat: biz(c, 'category_name')})));
  let f = items; if (cat !== 'All') f = f.filter((i) => i.cat === cat); if (search) f = f.filter((i) => biz(i, 'item_name').toLowerCase().includes(search.toLowerCase()) || biz(i, 'description').toLowerCase().includes(search.toLowerCase()));
  const cats = ['All', ...((menu&&menu.categories)||[]).filter((c) => (c.items||[]).length > 0).map((c) => biz(c, 'category_name'))];
  // An item is "customisable" when the owner configured any customer option for
  // it. Items without options keep the original one-click add behaviour.
  const customisable = (it) => (it.sizes || []).length > 0
    || (it.add_ons || []).length > 0
    || !!it.allow_customer_note;

  // Each cart line is keyed by item + chosen options, so the same item can be
  // ordered with different sizes / add-ons as separate lines.
  const lineKey = (line) => `${line.item_id}|${line.size_id || ''}|${(line.add_ons || []).map((a) => a.add_on_id).join(',')}`;

  const addConfigured = (line) => {
    const key = lineKey(line);
    setCart((p) => {
      const ex = p.find((e) => lineKey(e) === key);
      if (ex) return p.map((e) => (lineKey(e) === key ? { ...e, q: e.q + 1 } : e));
      return [...p, { ...line, q: 1, name: line.item_name, price: line.unit_price }];
    });
  };

  const add = (it) => {
    if (customisable(it)) {
      setCustomising(it);
      return;
    }
    addConfigured({
      item_id: it.id,
      item_name: biz(it, 'item_name'),
      size_id: null,
      size_name: null,
      add_ons: [],
      note: null,
      unit_price: Number(it.price || 0),
    });
  };

  const rem = (line) => setCart((p) => p.filter((e) => lineKey(e) !== lineKey(line)));
  const upd = (line, d) => setCart((p) => p.map((e) => {
    if (lineKey(e) !== lineKey(line)) return e;
    const q = e.q + d;
    return q <= 0 ? null : { ...e, q };
  }).filter(Boolean));
  const sub = cart.reduce((s, e) => s + Number(e.price) * e.q, 0);
  const vp = (menu && menu.vat_percentage) || 0; const va = sub * (vp / 100); const gt = sub + va; const cc = cart.reduce((s, e) => s + e.q, 0);

  return (
    <main className="menu-shell">
      <section className="restaurant-banner"><h1>{menu && menu.restaurant ? biz(menu.restaurant, 'restaurant_name') : '…'}</h1><p>{(menu&&menu.info)? biz(menu.info, 'description') : ''}</p>{resLabel ? <p className="selected-resource">{`${t('customer.msg.your_table')}: ${resLabel}`}</p> : null}</section>
      <div className="menu-toolbar"><div className="search-box"><input type="search" placeholder={t('customer.placeholder.search')} value={search} onChange={(e) => { setSearch(e.target.value); setCat('All'); }} /></div></div>
      <div className="category-filter">{cats.map((c) => <button key={c} className={`category-btn ${c===cat?'active':''}`} onClick={() => setCat(c)}>{c}</button>)}</div>
      <div className="menu-layout" style={{display:'grid',gridTemplateColumns:'1.7fr 0.8fr',gap:20,alignItems:'start'}}>
        <div className="menu-grid">
          {!menu && !error ? <Loading /> : null}
          {error ? <ErrorBox>{error}</ErrorBox> : null}
          {menu && f.length === 0 ? <EmptyState><T k="react.no_matching_items" /></EmptyState> : null}
          {f.map((it) => <article key={it.id} className="menu-card"><img src={it.image||'https://images.unsplash.com/photo-1544025162-d76694265947?auto=format&fit=crop&w=800&q=80'} alt={biz(it, 'item_name')} /><div className="card-body"><h3>{biz(it, 'item_name')}</h3><p>{biz(it, 'description')}</p><div className="card-meta"><span className="price-tag">{it.price} {t('shared.egp')}</span><button className="add-btn" onClick={() => add(it)}>+ {t('customer.btn.add_to_order')}</button></div></div></article>)}
        </div>
        <aside className="cart-summary">
          <h3><T k="customer.nav.my_order" /> ({cc})</h3>
          <div>{cart.length === 0 ? <div className="empty-state">{t('customer.msg.empty_cart')}</div> : cart.map((e) => <div key={lineKey(e)} className="cart-item"><span>{e.name}{e.size_name ? <small> · {e.size_name}</small> : null}{(e.add_ons || []).length > 0 ? <small> · {(e.add_ons || []).map((a) => a.name).join('، ')}</small> : null}{e.note ? <small> · {e.note}</small> : null}</span><div className="cart-qty"><button onClick={() => upd(e,-1)}>-</button><span>{e.q}</span><button onClick={() => upd(e,1)}>+</button></div><span>{(e.price*e.q).toFixed(2)}</span><button className="cart-remove" onClick={() => rem(e)}>×</button></div>)}</div>
          {cart.length > 0 ? <><div className="cart-totals"><div><span>{t('shared.subtotal')}:</span><span>{sub.toFixed(2)} {t('shared.egp')}</span></div><div><span>{t('shared.vat')} ({vp}%):</span><span>{va.toFixed(2)} {t('shared.egp')}</span></div><div className="cart-grand"><span>{t('shared.grand_total')}:</span><span>{gt.toFixed(2)} {t('shared.egp')}</span></div></div><Link className="checkout-link" to={`/customer/cart?restaurant=${rid}&branch=${bid}${resid?`&resource=${resid}`:''}`} state={{cart}}><T k="customer.btn.view_cart" /></Link></> : null}
        </aside>
      </div>

      <ItemOptionsModal
        item={customising}
        onClose={() => setCustomising(null)}
        onAdd={(line) => { addConfigured(line); setCustomising(null); }}
      />
    </main>
  );
}
