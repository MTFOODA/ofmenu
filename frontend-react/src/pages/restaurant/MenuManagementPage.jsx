/**
 * src/pages/restaurant/MenuManagementPage.jsx
 * ---------------------------------------------------------------------------
 * React port of menu-management (menu-fragment.html + js/restaurant.js).
 * PRIMARY_USER master-catalog management:
 *   Categories: list, add (modal), edit (modal), delete (confirm)
 *   Items:      list by category, add/edit (modal), delete (confirm),
 *               image URL OR device upload (FormData → POST /items/<id>/upload),
 *               price / description / category / validation
 * Endpoints: /api/categories/* and /api/items/* only (no new APIs).
 * The legacy window.confirm/alert flows are replaced by the shared modals.
 */
import { useCallback, useEffect, useState } from 'react';
import { API } from '../../api/endpoints.js';
import { useAuth } from '../../context/AuthContext.jsx';
import { useI18n } from '../../context/I18nContext.jsx';
import { useToast } from '../../context/ToastContext.jsx';
import Modal, { ConfirmDialog, Flash } from '../../components/Modal.jsx';
import { Loading, ErrorBox, EmptyState } from '../../components/states.jsx';
import ItemOptionsEditor from '../../components/ItemOptionsEditor.jsx';

const FALLBACK_IMAGE = 'https://images.unsplash.com/photo-1544025162-d76694265947?auto=format&fit=crop&w=800&q=80';

export default function MenuManagementPage() {
  const { user } = useAuth();
  const { t, biz } = useI18n();
  const restaurantId = user?.restaurant_id;

  const [categories, setCategories] = useState(null);
  const [items, setItems] = useState(null);
  const [loadError, setLoadError] = useState('');

  // Modal state
  const [categoryModal, setCategoryModal] = useState(null);   // { open, editing? }
  const [itemModal, setItemModal] = useState(null);           // { open, editing? }
  const [confirmState, setConfirmState] = useState(null);     // { kind, target }
  const [confirmBusy, setConfirmBusy] = useState(false);
  const [flash, setFlashRaw] = useState(null);
  const { showToast } = useToast();
  const setFlash = (m) => {
    setFlashRaw(m);
    if (m && m.message) showToast(m.message, null, m.type || 'info');
  };                   // { type, message }

  const load = useCallback(async () => {
    if (!restaurantId) return;
    setLoadError('');
    try {
      const [categoriesRes, itemsRes] = await Promise.all([
        API.listCategories(restaurantId),
        API.listItems(restaurantId)
      ]);
      setCategories(categoriesRes.categories || []);
      setItems(itemsRes.items || []);
    } catch (e) {
      setLoadError(e.message || t('shared.failed_load'));
      setCategories([]);
      setItems([]);
    }
  }, [restaurantId, t]);

  useEffect(() => { load(); }, [load]);

  const itemsOf = (catId) => (items || []).filter((i) => i.category_id === catId);

  const doConfirm = async () => {
    if (!confirmState) return;
    setConfirmBusy(true);
    try {
      if (confirmState.kind === 'category') {
        await API.deleteCategory(confirmState.target.id);
      } else {
        await API.deleteItem(confirmState.target.id);
      }
      setConfirmState(null);
      setFlash({ type: 'success', message: t('react.deleted_success') });
      await load();
    } catch (e) {
      setFlash({ type: 'error', message: e.message || t('shared.error') });
    }
    setConfirmBusy(false);
  };

  const renderCategory = (category) => {
    const catItems = itemsOf(category.id);
    return (
      <section key={category.id} className="category-section">
        <div className="category-header">
          <h3>{biz(category, 'category_name')}</h3>
          <div className="card-actions">
            <button
              type="button"
              className="small-btn edit"
              onClick={() => setCategoryModal({ open: true, editing: category })}
            >
              {t('shared.edit')}
            </button>
            <button
              type="button"
              className="small-btn delete"
              onClick={() => setConfirmState({ kind: 'category', target: category })}
            >
              {t('restaurant.btn.delete_category')}
            </button>
          </div>
        </div>

        <div className="item-grid">
          {catItems.map((item) => (
            <article key={item.id} className="management-card">
              <img src={item.image || FALLBACK_IMAGE} alt={biz(item, 'item_name')} loading="lazy" />
              <h4>{biz(item, 'item_name')}</h4>
              <p>{biz(item, 'description') || ''}</p>
              <span className="price">{item.price} {t('shared.egp')}</span>
              <div className="card-actions">
                <button type="button" className="small-btn edit" onClick={() => setItemModal({ open: true, editing: item })}>
                  {t('shared.edit')}
                </button>
                <button
                  type="button"
                  className="small-btn delete"
                  onClick={() => setConfirmState({ kind: 'item', target: item })}
                >
                  {t('shared.delete')}
                </button>
              </div>
            </article>
          ))}
          {!catItems.length ? <EmptyState>{t('restaurant.empty.no_items')}</EmptyState> : null}
        </div>
      </section>
    );
  };

  return (
    <>
      <div className="page-title-row">
        <h1>{t('restaurant.page.menu_management')}</h1>
        <div className="top-actions">
          <button
            type="button"
            className="primary-action"
            onClick={() => setCategoryModal({ open: true, editing: null })}
          >
            {t('restaurant.section.add_category')}
          </button>
          <button
            type="button"
            className="primary-action"
            onClick={() => setItemModal({ open: true, editing: null })}
            disabled={!categories || !categories.length}
            title={!categories || !categories.length ? t('react.no_categories_yet') : undefined}
          >
            {t('restaurant.section.add_item')}
          </button>
        </div>
      </div>

      {flash ? <Flash message={flash.message} type={flash.type} /> : null}
      {loadError ? <ErrorBox>{loadError}</ErrorBox> : null}

      <div id="categoryPanel">
        {categories === null ? <Loading /> : null}
        {Array.isArray(categories) && categories.length === 0 && !loadError ? (
          <EmptyState>{t('react.no_categories_yet')}</EmptyState>
        ) : null}
        {Array.isArray(categories) ? categories.map(renderCategory) : null}
      </div>

      {/* ---- Category modal (add / edit) ---- */}
      <CategoryModal
        state={categoryModal}
        onClose={() => setCategoryModal(null)}
        onSaved={async () => {
          setCategoryModal(null);
          setFlash({ type: 'success', message: categoryModal?.editing ? t('react.updated_success') : t('react.created_success') });
          await load();
        }}
      />

      {/* ---- Item modal (add / edit, incl. image upload) ---- */}
      <ItemModal
        state={itemModal}
        categories={categories || []}
        restaurantId={restaurantId}
        onClose={() => setItemModal(null)}
        onSaved={async () => {
          setItemModal(null);
          setFlash({ type: 'success', message: itemModal?.editing ? t('react.updated_success') : t('react.created_success') });
          await load();
        }}
      />

      {/* ---- Delete confirmations ---- */}
      <ConfirmDialog
        open={!!confirmState}
        title={t('shared.delete')}
        message={confirmState?.kind === 'category'
          ? t('react.confirm_delete_category')
          : t('react.confirm_delete_item')}
        busy={confirmBusy}
        onConfirm={doConfirm}
        onCancel={() => setConfirmState(null)}
      />
    </>
  );
}

/* ------------------------- Category modal (add/edit) ---------------------- */

function CategoryModal({ state, onClose, onSaved }) {
  const { t } = useI18n();
  const open = !!state?.open;
  const editing = state?.editing || null;
  // Bilingual category name (Phase 7): BOTH languages are required.
  const [nameAr, setNameAr] = useState('');
  const [nameEn, setNameEn] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (open) {
      setNameAr(editing ? (editing.category_name_ar || editing.category_name || '') : '');
      setNameEn(editing ? (editing.category_name_en || editing.category_name || '') : '');
      setError('');
      setBusy(false);
    }
  }, [open, editing]);

  const save = async () => {
    if (!nameAr.trim()) { setError(t('biz.error.name_ar_required')); return; }
    if (!nameEn.trim()) { setError(t('biz.error.name_en_required')); return; }
    setBusy(true);
    setError('');
    try {
      const payload = { category_name_ar: nameAr.trim(), category_name_en: nameEn.trim() };
      if (editing) {
        await API.updateCategory(editing.id, payload);
      } else {
        await API.createCategory(payload);
      }
      onSaved();
    } catch (e) {
      setError(e.message || t('shared.error'));
      setBusy(false);
    }
  };

  return (
    <Modal
      open={open}
      title={editing ? t('react.edit_category') : t('restaurant.section.add_category')}
      onClose={busy ? undefined : onClose}
    >
      <div className="field full">
        <label htmlFor="categoryNameArInput">{t('biz.name_ar')}</label>
        <input
          id="categoryNameArInput"
          type="text"
          dir="rtl"
          placeholder={t('restaurant.placeholder.category')}
          value={nameAr}
          disabled={busy}
          onChange={(e) => setNameAr(e.target.value)}
          onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); save(); } }}
        />
      </div>
      <div className="field full">
        <label htmlFor="categoryNameEnInput">{t('biz.name_en')}</label>
        <input
          id="categoryNameEnInput"
          type="text"
          dir="ltr"
          placeholder={t('restaurant.placeholder.category')}
          value={nameEn}
          disabled={busy}
          onChange={(e) => setNameEn(e.target.value)}
          onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); save(); } }}
        />
        {error ? <ErrorBox>{error}</ErrorBox> : null}
      </div>
      <div className="modal-actions">
        <button type="button" className="secondary-action" disabled={busy} onClick={onClose}>
          {t('shared.cancel')}
        </button>
        <button type="button" className="primary-btn" disabled={busy} onClick={save}>
          {busy ? t('shared.loading') : t('shared.save')}
        </button>
      </div>
    </Modal>
  );
}

/* -------------------- Item modal (add/edit + image upload) ---------------- */

function ItemModal({ state, categories, restaurantId, onClose, onSaved }) {
  const { t, biz } = useI18n();
  const open = !!state?.open;
  const editing = state?.editing || null;

  // Bilingual item fields (Phase 7): both name languages are required and the
  // description pair must stay consistent (empty in both = no description).
  const [form, setForm] = useState({
    name_ar: '', name_en: '', description_ar: '', description_en: '',
    price: '0', image: '', categoryId: '',
    // Phase 8 customer-facing configuration
    is_visible_to_customer: true, allow_customer_note: false,
    min_addons: '0', max_addons: '',
    sizes: [], add_ons: [],
  });
  // sizeId -> price string typed by the owner for THIS item
  const [sizePrice, setSizePrice] = useState({});
  const [available, setAvailable] = useState(true);
  const [file, setFile] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (open) {
      setForm(editing ? {
        name_ar: editing.item_name_ar || editing.item_name || '',
        name_en: editing.item_name_en || editing.item_name || '',
        description_ar: editing.description_ar || editing.description || '',
        description_en: editing.description_en || editing.description || '',
        price: String(editing.price ?? 0),
        image: editing.image || '',
        categoryId: String(editing.category_id || (categories[0] ? categories[0].id : '')),
        is_visible_to_customer: editing.is_visible_to_customer !== false,
        allow_customer_note: !!editing.allow_customer_note,
        min_addons: String(editing.min_addons ?? 0),
        max_addons: editing.max_addons == null ? '' : String(editing.max_addons),
        sizes: (editing.sizes || []).map((s) => ({
          size_id: Number(s.size_id),
          price: s.has_custom_price ? String(s.price) : '',
        })),
        add_ons: (editing.add_ons || []).map((a) => ({ add_on_id: Number(a.add_on_id) })),
      } : {
        name_ar: '', name_en: '', description_ar: '', description_en: '',
        price: '0', image: '',
        categoryId: categories[0] ? String(categories[0].id) : '',
        is_visible_to_customer: true, allow_customer_note: false,
        min_addons: '0', max_addons: '',
        sizes: [], add_ons: [],
      });
      // Seed the per-size price inputs from the saved item.
      const seeded = {};
      (editing?.sizes || []).forEach((s) => {
        seeded[Number(s.size_id)] = s.has_custom_price ? String(s.price) : '';
      });
      setSizePrice(seeded);
      setAvailable(true);
      setFile(null);
      setError('');
      setBusy(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, editing]);

  // setField is used both for DOM inputs and for the options editor, which
  // calls it with a VALUE instead of an event.
  const setField = (name) => (arg) => {
    const value = arg && arg.target !== undefined ? arg.target.value : arg;
    setForm((prev) => ({ ...prev, [name]: value }));
  };


  const save = async (e) => {
    e.preventDefault();
    if (!form.name_ar.trim()) { setError(t('biz.error.name_ar_required')); return; }
    if (!form.name_en.trim()) { setError(t('biz.error.name_en_required')); return; }
    const descAr = form.description_ar.trim();
    const descEn = form.description_en.trim();
    if (Boolean(descAr) !== Boolean(descEn)) { setError(t('biz.error.description_pair')); return; }
    if (!form.categoryId) { setError(t('shared.all_required')); return; }
    const price = Number(form.price || 0);
    if (Number.isNaN(price) || price < 0) { setError(t('shared.all_required')); return; }

    setBusy(true);
    setError('');
    try {
      const payload = {
        item_name_ar: form.name_ar.trim(),
        item_name_en: form.name_en.trim(),
        description_ar: descAr || null,
        description_en: descEn || null,
        price,
        image: form.image.trim() || null,
        category_id: Number(form.categoryId),
        // Phase 8: visibility, note flag, limits and the option links. Only
        // IDS and per-item size prices travel — the server re-validates all of
        // them and computes the real prices itself.
        is_visible_to_customer: form.is_visible_to_customer !== false,
        allow_customer_note: !!form.allow_customer_note,
        min_addons: Number(form.min_addons || 0),
        // An empty maximum means UNLIMITED, sent as null (never a big number).
        max_addons: form.max_addons === '' || form.max_addons == null
          ? null
          : Number(form.max_addons),
        sizes: (form.sizes || []).map((s) => ({
          size_id: Number(s.size_id),
          // Empty price = inherit the item's base price.
          price: sizePrice[s.size_id] === '' || sizePrice[s.size_id] == null
            ? ''
            : Number(sizePrice[s.size_id]),
        })),
        add_ons: (form.add_ons || []).map((a) => Number(a.add_on_id)),
      };
      let savedItemId;
      if (editing) {
        const res = await API.updateItem(editing.id, payload);
        savedItemId = (res && res.item && res.item.id) || editing.id;
      } else {
        const res = await API.createItem(payload);
        savedItemId = (res && res.item && res.item.id) || null;
      }

      // Device upload — same FormData contract as the legacy implementation
      // (POST /items/<id>/upload with a multipart 'image' field).
      if (savedItemId && file) {
        const fd = new FormData();
        fd.append('image', file);
        await API.uploadItemImage(savedItemId, fd);
      }

      onSaved();
    } catch (err) {
      setError(err.message || t('shared.error'));
      setBusy(false);
    }
  };

  return (
    <Modal
      open={open}
      title={editing ? t('react.edit_item') : t('restaurant.section.add_item')}
      onClose={busy ? undefined : onClose}
    >
      <form onSubmit={save} noValidate>
        <div className="form-grid">
          <div className="field full">
            <label htmlFor="itemNameAr">{t('biz.name_ar')}</label>
            <input id="itemNameAr" type="text" dir="rtl" required value={form.name_ar} disabled={busy} onChange={setField('name_ar')} />
          </div>
          <div className="field full">
            <label htmlFor="itemNameEn">{t('biz.name_en')}</label>
            <input id="itemNameEn" type="text" dir="ltr" required value={form.name_en} disabled={busy} onChange={setField('name_en')} />
          </div>
          <div className="field full">
            <label htmlFor="itemDescriptionAr">{t('biz.description_ar')}</label>
            <textarea id="itemDescriptionAr" rows={3} dir="rtl" value={form.description_ar} disabled={busy} onChange={setField('description_ar')} />
          </div>
          <div className="field full">
            <label htmlFor="itemDescriptionEn">{t('biz.description_en')}</label>
            <textarea id="itemDescriptionEn" rows={3} dir="ltr" value={form.description_en} disabled={busy} onChange={setField('description_en')} />
          </div>
          <div className="field">
            <label htmlFor="itemPrice">{t('restaurant.table.price')}</label>
            <input id="itemPrice" type="number" min="0" step="0.01" value={form.price} disabled={busy} onChange={setField('price')} />
          </div>
          <div className="field">
            <label htmlFor="itemCategory">{t('restaurant.table.category')}</label>
            <select id="itemCategory" value={form.categoryId} disabled={busy} onChange={setField('categoryId')}>
              {categories.map((c) => (
                <option key={c.id} value={c.id}>{biz(c, 'category_name')}</option>
              ))}
            </select>
          </div>
          <div className="field full">
            <label htmlFor="itemImage">{t('restaurant.label.image_url')}</label>
            <input
              id="itemImage"
              type="url"
              placeholder="https://example.com/image.jpg"
              value={form.image}
              disabled={busy}
              onChange={setField('image')}
            />
          </div>
          <div className="field full">
            <label htmlFor="itemImageFile">{t('restaurant.label.upload_device')}</label>
            <input
              id="itemImageFile"
              type="file"
              accept="image/png,image/jpeg,image/gif,image/webp"
              disabled={busy}
              onChange={(e) => setFile(e.target.files && e.target.files[0] ? e.target.files[0] : null)}
            />
          </div>
          <div className="field full">
            <label className="toggle-row">
              <input
                id="itemAvailable"
                type="checkbox"
                checked={available}
                disabled
                onChange={() => {}}
              />
              <span>{t('shared.active')}</span>
            </label>
            <small className="text-muted">{t('react.available_at_branch')}</small>
          </div>

          {/* Customer-facing configuration: visibility, sizes, add-ons, note */}
          <ItemOptionsEditor
            restaurantId={restaurantId}
            form={form}
            setField={setField}
            sizePrice={sizePrice}
            setSizePrice={setSizePrice}
            itemPrice={Number(form.price || 0)}
          />
        </div>

        {error ? <ErrorBox>{error}</ErrorBox> : null}

        <div className="modal-actions">
          <button type="button" className="secondary-action" disabled={busy} onClick={onClose}>
            {t('shared.cancel')}
          </button>
          <button type="submit" className="primary-btn" disabled={busy}>
            {busy ? t('shared.loading') : t('restaurant.btn.save_item')}
          </button>
        </div>
      </form>
    </Modal>
  );
}





