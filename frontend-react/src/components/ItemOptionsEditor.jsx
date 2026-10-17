/**
 * src/components/ItemOptionsEditor.jsx
 * ---------------------------------------------------------------------------
 * The "Customer options" section of the Add / Edit Item form.
 *
 * Owns everything the restaurant owner configures for a single item:
 *   • visibility to customers
 *   • the customer-note toggle
 *   • which sizes are offered, with an item-specific price per size
 *   • which add-ons are offered
 *   • how many add-ons the customer may pick (min / max, max = unlimited)
 *
 * It also hosts the two reusable libraries (sizes + add-ons), which are
 * restaurant-owned records shared across items. Styled exclusively with the
 * EXISTING dashboard classes (.form-grid, .field, .toggle-row, .modal) so the
 * restaurant design language is unchanged.
 *
 * All bilingual labels come from the DB *_ar / *_en columns via biz(); no
 * language is ever hardcoded in this component.
 */
import { useCallback, useEffect, useState } from 'react';
import { API } from '../api/endpoints.js';
import { useI18n } from '../context/I18nContext.jsx';
import Modal, { ConfirmDialog } from './Modal.jsx';
import { ErrorBox } from './states.jsx';

/* ------------------------------------------------------------------ */
/* Reusable size / add-on library manager                             */
/* ------------------------------------------------------------------ */
function LibraryModal({ open, kind, restaurantId, onClose, onChanged, onSelectForItem, selectedIds }) {
  const { t, biz } = useI18n();
  const [list, setList] = useState([]);
  const [draft, setDraft] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(null);

  const isSize = kind === 'size';

  const load = useCallback(async () => {
    try {
      const res = isSize ? await API.listSizes(restaurantId) : await API.listAddOns(restaurantId);
      setList(isSize ? (res.sizes || []) : (res.add_ons || []));
      setError('');
    } catch (e) {
      setError(e.message || t('shared.failed_load'));
    }
  }, [restaurantId, isSize, t]);

  useEffect(() => { if (open) load(); }, [open, load]);

  const setField = (k) => (e) => setDraft((p) => ({ ...p, [k]: e.target.value }));

  const save = async () => {
    if (!draft.name_ar?.trim() || !draft.name_en?.trim()) {
      setError(t('biz.both_languages_required'));
      return;
    }
    if (!isSize && Number(draft.price || 0) < 0) {
      setError(t('shared.error'));
      return;
    }
    setBusy(true);
    setError('');
    try {
      const payload = isSize
        ? { name_ar: draft.name_ar.trim(), name_en: draft.name_en.trim() }
        : {
            name_ar: draft.name_ar.trim(),
            name_en: draft.name_en.trim(),
            description_ar: (draft.description_ar || '').trim() || '',
            description_en: (draft.description_en || '').trim() || '',
            price: Number(draft.price || 0),
          };
      if (draft.id) {
        if (isSize) await API.updateSize(draft.id, payload);
        else await API.updateAddOn(draft.id, payload);
      } else if (isSize) await API.createSize(payload);
      else await API.createAddOn(payload);
      setDraft(null);
      await load();
      onChanged();
    } catch (e) {
      setError(e.message || t('shared.error'));
    }
    setBusy(false);
  };

  const doDelete = async () => {
    if (!confirmDelete) return;
    setBusy(true);
    try {
      if (isSize) await API.deleteSize(confirmDelete.id);
      else await API.deleteAddOn(confirmDelete.id);
      setConfirmDelete(null);
      await load();
      onChanged();
    } catch (e) {
      setError(e.message || t('shared.error'));
    }
    setBusy(false);
  };

  const renderAddButton = () => (
    <div className="field full">
      <button
        type="button"
        className="secondary-action"
        disabled={busy}
        onClick={() => {
          setError('');
          setDraft({
            name_ar: '', name_en: '',
            description_ar: '', description_en: '', price: 0,
          });
        }}
      >
        + {isSize ? t('opt.new_size') : t('opt.new_add_on')}
      </button>
    </div>
  );

  const renderDraft = () => (
    <div className="field full">
      <hr />
      <h4 style={{ margin: '0 0 10px' }}>
        {draft.id
          ? t('shared.edit')
          : (isSize ? t('opt.new_size') : t('opt.new_add_on'))}
      </h4>
      <div className="form-grid">
        <div className="field">
          <label htmlFor="libNameAr">{t('biz.name_ar')}</label>
          <input id="libNameAr" type="text" dir="rtl" required value={draft.name_ar}
                 disabled={busy} onChange={setField('name_ar')} />
        </div>
        <div className="field">
          <label htmlFor="libNameEn">{t('biz.name_en')}</label>
          <input id="libNameEn" type="text" dir="ltr" required value={draft.name_en}
                 disabled={busy} onChange={setField('name_en')} />
        </div>
        {!isSize ? (
          <>
            <div className="field">
              <label htmlFor="libDescAr">{t('biz.description_ar')}</label>
              <input id="libDescAr" type="text" dir="rtl" value={draft.description_ar}
                     disabled={busy} onChange={setField('description_ar')} />
            </div>
            <div className="field">
              <label htmlFor="libDescEn">{t('biz.description_en')}</label>
              <input id="libDescEn" type="text" dir="ltr" value={draft.description_en}
                     disabled={busy} onChange={setField('description_en')} />
            </div>
            <div className="field">
              <label htmlFor="libPrice">{t('opt.add_on_price')}</label>
              <input id="libPrice" type="number" min="0" step="0.01" value={draft.price}
                     disabled={busy} onChange={setField('price')} />
            </div>
          </>
        ) : null}
      </div>
      <div className="modal-actions">
        <button type="button" className="secondary-action" disabled={busy}
                onClick={() => setDraft(null)}>
          {t('shared.cancel')}
        </button>
        <button type="button" className="primary-btn" disabled={busy} onClick={save}>
          {busy ? t('shared.loading') : t('shared.save')}
        </button>
      </div>
    </div>
  );

  return (
    <>
      <Modal
        open={open}
        title={isSize ? t('opt.size_library') : t('opt.add_on_library')}
        onClose={busy ? undefined : onClose}
      >
        <div className="form-grid">
          <div className="field full">
            <p className="text-muted" style={{ margin: 0 }}>{t('opt.library_hint')}</p>
          </div>

          {list.length === 0 ? (
            <div className="field full">
              <p className="text-muted">{isSize ? t('opt.no_sizes') : t('opt.no_add_ons')}</p>
            </div>
          ) : list.map((entry) => {
            const checked = (selectedIds || []).includes(Number(entry.id));
            return (
              <div className="field full" key={entry.id}>
                <div className="toggle-row" style={{ gap: 10, flexWrap: 'wrap' }}>
                  <label style={{ display: 'flex', alignItems: 'center', gap: 8, flex: 1 }}>
                    <input
                      type="checkbox"
                      checked={checked}
                      disabled={busy}
                      onChange={() => onSelectForItem(entry.id, !checked)}
                    />
                    <strong>{biz(entry, 'name')}</strong>
                  </label>
                  {!isSize ? (
                    <span className="price-tag">+{Number(entry.price || 0)} {t('shared.egp')}</span>
                  ) : null}
                  <button
                    type="button"
                    className="btn btn-ghost btn-sm"
                    disabled={busy}
                    onClick={() => {
                      setError('');
                      setDraft({
                        id: entry.id,
                        name_ar: entry.name_ar || '',
                        name_en: entry.name_en || '',
                        description_ar: entry.description_ar || '',
                        description_en: entry.description_en || '',
                        price: entry.price != null ? entry.price : 0,
                      });
                    }}
                  >
                    {t('shared.edit')}
                  </button>
                  <button
                    type="button"
                    className="btn btn-danger btn-sm"
                    disabled={busy}
                    onClick={() => setConfirmDelete(entry)}
                  >
                    {t('shared.delete')}
                  </button>
                </div>
              </div>
            );
          })}

          {error ? <div className="field full"><ErrorBox>{error}</ErrorBox></div> : null}
          {draft ? renderDraft() : renderAddButton()}
        </div>
      </Modal>

      <ConfirmDialog
        open={!!confirmDelete}
        title={t('shared.delete')}
        message={t('react.confirm_delete_item')}
        confirmLabel={t('shared.delete')}
        busy={busy}
        onConfirm={doDelete}
        onCancel={() => setConfirmDelete(null)}
      />
    </>
  );
}

/* ------------------------------------------------------------------ */
/* The item-level options section                                     */
/* ------------------------------------------------------------------ */
export default function ItemOptionsEditor({
  restaurantId, form, setField, sizePrice, setSizePrice, itemPrice,
}) {
  const { t, biz } = useI18n();
  const [sizes, setSizes] = useState([]);
  const [addOns, setAddOns] = useState([]);
  const [library, setLibrary] = useState(null); // 'size' | 'addon' | null
  const [loadError, setLoadError] = useState('');

  const loadLibraries = useCallback(async () => {
    if (!restaurantId) return;
    try {
      const [s, a] = await Promise.all([
        API.listSizes(restaurantId),
        API.listAddOns(restaurantId),
      ]);
      setSizes(s.sizes || []);
      setAddOns(a.add_ons || []);
      setLoadError('');
    } catch (e) {
      setLoadError(e.message || t('shared.failed_load'));
    }
  }, [restaurantId, t]);

  useEffect(() => { loadLibraries(); }, [loadLibraries]);

  const selectedSizeIds = (form.sizes || []).map((s) => Number(s.size_id));
  const selectedAddOnIds = (form.add_ons || []).map((a) => Number(a.add_on_id));

  const toggleSize = (sizeId, on) => {
    const current = form.sizes || [];
    if (on) {
      if (current.some((s) => Number(s.size_id) === Number(sizeId))) return;
      // Default to the item's base price so the owner only edits differences.
      setField('sizes')([...current, { size_id: Number(sizeId), price: String(itemPrice || 0) }]);
    } else {
      setField('sizes')(current.filter((s) => Number(s.size_id) !== Number(sizeId)));
    }
  };

  const toggleAddOn = (addOnId, on) => {
    const current = form.add_ons || [];
    if (on) {
      if (current.some((a) => Number(a.add_on_id) === Number(addOnId))) return;
      setField('add_ons')([...current, { add_on_id: Number(addOnId) }]);
    } else {
      setField('add_ons')(current.filter((a) => Number(a.add_on_id) !== Number(addOnId)));
    }
  };

  return (
    <div className="field full">
      <hr />
      <h4 style={{ margin: '0 0 4px' }}>{t('opt.section_options')}</h4>

      {loadError ? <ErrorBox>{loadError}</ErrorBox> : null}

      {/* ---- visibility + note toggles ---- */}
      <label className="toggle-row">
        <input
          type="checkbox"
          checked={form.is_visible_to_customer !== false}
          onChange={(e) => setField('is_visible_to_customer')(e.target.checked)}
        />
        <span>{t('opt.show_to_customers')}</span>
      </label>
      <small className="text-muted">{t('opt.show_to_customers_hint')}</small>

      <label className="toggle-row">
        <input
          type="checkbox"
          checked={!!form.allow_customer_note}
          onChange={(e) => setField('allow_customer_note')(e.target.checked)}
        />
        <span>{t('opt.allow_note')}</span>
      </label>
      <small className="text-muted">{t('opt.allow_note_hint')}</small>

      {/* ---- SIZES ---- */}
      <div style={{ marginTop: 16 }}>
        <div className="toggle-row" style={{ gap: 10 }}>
          <strong style={{ flex: 1 }}>{t('opt.sizes')}</strong>
          <button type="button" className="btn btn-ghost btn-sm" onClick={() => setLibrary('size')}>
            {t('opt.manage_sizes')}
          </button>
        </div>
        <small className="text-muted">{t('opt.sizes_hint')}</small>

        {sizes.length === 0 ? (
          <p className="text-muted">{t('opt.no_sizes')}</p>
        ) : (
          <div className="form-grid" style={{ marginTop: 8 }}>
            {sizes.map((s) => {
              const on = selectedSizeIds.includes(Number(s.id));
              return (
                <div className="field" key={s.id}>
                  <label className="toggle-row">
                    <input
                      type="checkbox"
                      checked={on}
                      onChange={(e) => toggleSize(s.id, e.target.checked)}
                    />
                    <span>{biz(s, 'name')}</span>
                  </label>
                  {on ? (
                    <input
                      type="number"
                      min="0"
                      step="0.01"
                      aria-label={`${biz(s, 'name')} ${t('opt.size_price')}`}
                      value={sizePrice[s.id] ?? ''}
                      placeholder={String(itemPrice || 0)}
                      onChange={(e) => setSizePrice((prev) => ({ ...prev, [s.id]: e.target.value }))}
                    />
                  ) : null}
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* ---- ADD-ONS ---- */}
      <div style={{ marginTop: 16 }}>
        <div className="toggle-row" style={{ gap: 10 }}>
          <strong style={{ flex: 1 }}>{t('opt.add_ons')}</strong>
          <button type="button" className="btn btn-ghost btn-sm" onClick={() => setLibrary('addon')}>
            {t('opt.manage_add_ons')}
          </button>
        </div>
        <small className="text-muted">{t('opt.add_ons_hint')}</small>

        {addOns.length === 0 ? (
          <p className="text-muted">{t('opt.no_add_ons')}</p>
        ) : (
          <div className="form-grid" style={{ marginTop: 8 }}>
            {addOns.map((a) => (
              <div className="field" key={a.id}>
                <label className="toggle-row">
                  <input
                    type="checkbox"
                    checked={selectedAddOnIds.includes(Number(a.id))}
                    onChange={(e) => toggleAddOn(a.id, e.target.checked)}
                  />
                  <span>
                    {biz(a, 'name')}
                    {' '}
                    <span className="price-tag">+{Number(a.price || 0)} {t('shared.egp')}</span>
                  </span>
                </label>
              </div>
            ))}
          </div>
        )}

        {/* ---- selection limits ---- */}
        <div className="form-grid" style={{ marginTop: 8 }}>
          <div className="field">
            <label htmlFor="optMinAddons">{t('opt.min_addons')}</label>
            <input
              id="optMinAddons" type="number" min="0" step="1"
              value={form.min_addons ?? 0}
              onChange={(e) => setField('min_addons')(e.target.value)}
            />
          </div>
          <div className="field">
            <label htmlFor="optMaxAddons">{t('opt.max_addons')}</label>
            <input
              id="optMaxAddons" type="number" min="0" step="1"
              // Empty = unlimited (null on the server, never a sentinel number)
              value={form.max_addons ?? ''}
              placeholder={t('opt.unlimited')}
              onChange={(e) => setField('max_addons')(e.target.value)}
            />
          </div>
          <div className="field full">
            <small className="text-muted">{t('opt.limits_hint')}</small>
          </div>
        </div>
      </div>

      <LibraryModal
        open={!!library}
        kind={library === 'size' ? 'size' : 'addon'}
        restaurantId={restaurantId}
        selectedIds={library === 'size' ? selectedSizeIds : selectedAddOnIds}
        onSelectForItem={library === 'size' ? toggleSize : toggleAddOn}
        onChanged={loadLibraries}
        onClose={() => setLibrary(null)}
      />
    </div>
  );
}
