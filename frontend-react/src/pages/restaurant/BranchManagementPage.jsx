/**
 * src/pages/restaurant/BranchManagementPage.jsx
 * ---------------------------------------------------------------------------
 * React port of branch-management (branch-fragment.html + branch-management.js).
 * PRIMARY_USER only: create branches, list branches, edit branch (name / code /
 * address / total resources / status) via the existing PUT /branches/<id>.
 * The allocation cap is an ALLOCATION (tables) — same semantics the
 * backend enforces (it rejects lowering the cap below configured resources).
 */
import { useCallback, useEffect, useState } from 'react';
import { API } from '../../api/endpoints.js';
import { useAuth } from '../../context/AuthContext.jsx';
import { useI18n } from '../../context/I18nContext.jsx';
import { useToast } from '../../context/ToastContext.jsx';
import Modal, { Flash } from '../../components/Modal.jsx';
import { DataTable, Pill } from '../../components/ui.jsx';
import { ErrorBox } from '../../components/states.jsx';

export default function BranchManagementPage() {
  const { user } = useAuth();
  const { t, biz } = useI18n();
  const restaurantId = user?.restaurant_id;

  const [branches, setBranches] = useState(null);
  const [loadError, setLoadError] = useState('');
  const [form, setForm] = useState({ branch_name_ar: '', branch_name_en: '', branch_code: '', address: '', total_resources: 8 });
  const [formError, setFormError] = useState('');
  const [busy, setBusy] = useState(false);
  const [flash, setFlashRaw] = useState(null);
  const { showToast } = useToast();
  const setFlash = (m) => {
    setFlashRaw(m);
    if (m && m.message) showToast(m.message, null, m.type || 'info');
  };
  const [editing, setEditing] = useState(null); // branch being edited
  const [editError, setEditError] = useState('');
  const [editBusy, setEditBusy] = useState(false);

  const load = useCallback(async () => {
    if (!restaurantId) return;
    try {
      const res = await API.listBranches(restaurantId);
      setBranches(res.branches || []);
      setLoadError('');
    } catch (e) {
      setLoadError(e.message || t('shared.failed_load'));
      setBranches([]);
    }
  }, [restaurantId, t]);

  useEffect(() => { load(); }, [load]);

  const setField = (name) => (e) => setForm((prev) => ({ ...prev, [name]: e.target.value }));

  const createBranch = async (e) => {
    e.preventDefault();
    setFormError('');
    // Both languages are required; the backend rejects a partial name.
    if (!form.branch_name_ar.trim() || !form.branch_name_en.trim()) {
      setFormError(t('biz.both_languages_required'));
      return;
    }
    setBusy(true);
    try {
      await API.createBranch({
        branch_name_ar: form.branch_name_ar.trim(),
        branch_name_en: form.branch_name_en.trim(),
        branch_code: form.branch_code.trim(),
        address: form.address.trim(),
        // Primary user defines the TOTAL allocation (NOT a table count).
        total_resources: Math.max(1, parseInt(form.total_resources, 10) || 1)
      });
      setFlash({ type: 'success', message: t('react.created_success') });
      setForm({ branch_name_ar: '', branch_name_en: '', branch_code: '', address: '', total_resources: 8 });
      await load();
    } catch (err) {
      setFormError(err.message || t('shared.error'));
    }
    setBusy(false);
  };

  const saveEdit = async () => {
    if (!editing) return;
    if (!editing.branch_name_ar?.trim() || !editing.branch_name_en?.trim()) {
      setEditError(t('biz.both_languages_required'));
      return;
    }
    setEditBusy(true);
    setEditError('');
    try {
      await API.updateBranch(editing.id, {
        branch_name_ar: editing.branch_name_ar.trim(),
        branch_name_en: editing.branch_name_en.trim(),
        branch_code: (editing.branch_code || '').trim(),
        address: (editing.address || '').trim(),
        total_resources: Math.max(1, parseInt(editing.total_resources, 10) || 1),
        status: editing.status
      });
      setEditing(null);
      setFlash({ type: 'success', message: t('react.updated_success') });
      await load();
    } catch (err) {
      setEditError(err.message || t('shared.error'));
      setEditBusy(false);
    }
  };

  return (
    <>
      <div className="page-title-row">
        <h1>{t('shared.branches')}</h1>
      </div>

      {flash ? <Flash message={flash.message} type={flash.type} /> : null}

      {/* Create Branch */}
      <section className="admin-section">
        <h2>{t('restaurant.btn.create_branch')}</h2>
        <form onSubmit={createBranch} noValidate>
          <div className="form-grid">
            <div className="field">
              <label htmlFor="branchNameAr">{t('biz.branch_name_ar')}</label>
              <input
                id="branchNameAr"
                type="text"
                dir="rtl"
                required
                value={form.branch_name_ar}
                disabled={busy}
                onChange={setField('branch_name_ar')}
              />
            </div>
            <div className="field">
              <label htmlFor="branchNameEn">{t('biz.branch_name_en')}</label>
              <input
                id="branchNameEn"
                type="text"
                dir="ltr"
                required
                value={form.branch_name_en}
                disabled={busy}
                onChange={setField('branch_name_en')}
              />
            </div>
            <div className="field">
              <label htmlFor="branchCode">{t('restaurant.label.branch_code')}</label>
              <input id="branchCode" type="text" value={form.branch_code} disabled={busy} onChange={setField('branch_code')} />
            </div>
            <div className="field full">
              <label htmlFor="branchAddress">{t('restaurant.label.address')}</label>
              <input id="branchAddress" type="text" value={form.address} disabled={busy} onChange={setField('address')} />
            </div>
            <div className="field">
              <label htmlFor="branchTotalResources">{t('restaurant.label.total_resources')}</label>
              <input
                id="branchTotalResources"
                type="number"
                min="1"
                value={form.total_resources}
                required
                disabled={busy}
                onChange={setField('total_resources')}
              />
              <small className="field-hint">{t('restaurant.hint.branch_resources')}</small>
            </div>
          </div>
          {formError ? <ErrorBox>{formError}</ErrorBox> : null}
          <div className="form-actions">
            <button type="submit" className="primary-btn" disabled={busy}>
              {busy ? t('shared.loading') : t('restaurant.btn.create')}
            </button>
          </div>
        </form>
      </section>

      {/* Branches list */}
      <section className="admin-section">
        <h2>{t('shared.branches')}</h2>
        <DataTable
          loading={branches === null}
          rows={branches || []}
          emptyMessage={t('react.no_branches_yet')}
          columns={[
            { key: 'branch_name', label: t('react.th.branch_name'), render: (b) => <strong>{biz(b, 'branch_name')}</strong> },
            { key: 'branch_code', label: t('react.th.code'), render: (b) => b.branch_code || '—' },
            { key: 'address', label: t('restaurant.label.address'), render: (b) => b.address || '—' },
            { key: 'total_resources', label: t('react.th.total_resources'), render: (b) => b.total_resources ?? 0 },
            { key: 'status', label: t('shared.status'), render: (b) => <Pill value={b.status} variant={b.status} /> },
            {
              key: 'actions',
              label: t('react.th.actions'),
              render: (b) => (
                <button type="button" className="btn btn-ghost btn-sm" onClick={() => { setEditing({ ...b }); setEditError(''); }}>
                  {t('shared.edit')}
                </button>
              )
            }
          ]}
        />
        {loadError ? <ErrorBox>{loadError}</ErrorBox> : null}
      </section>

      {/* Edit branch modal */}
      <Modal
        open={!!editing}
        title={t('react.edit_branch')}
        onClose={editBusy ? undefined : () => setEditing(null)}
      >
        {editing ? (
          <>
            <div className="form-grid">
              <div className="field">
                <label htmlFor="editBranchNameAr">{t('biz.branch_name_ar')}</label>
                <input
                  id="editBranchNameAr" type="text" dir="rtl" required
                  value={editing.branch_name_ar || ''} disabled={editBusy}
                  onChange={(e) => setEditing((p) => ({ ...p, branch_name_ar: e.target.value }))}
                />
              </div>
              <div className="field">
                <label htmlFor="editBranchNameEn">{t('biz.branch_name_en')}</label>
                <input
                  id="editBranchNameEn" type="text" dir="ltr" required
                  value={editing.branch_name_en || ''} disabled={editBusy}
                  onChange={(e) => setEditing((p) => ({ ...p, branch_name_en: e.target.value }))}
                />
              </div>
              <div className="field">
                <label htmlFor="editBranchCode">{t('restaurant.label.branch_code')}</label>
                <input
                  id="editBranchCode" type="text" value={editing.branch_code || ''} disabled={editBusy}
                  onChange={(e) => setEditing((p) => ({ ...p, branch_code: e.target.value }))}
                />
              </div>
              <div className="field full">
                <label htmlFor="editBranchAddress">{t('restaurant.label.address')}</label>
                <input
                  id="editBranchAddress" type="text" value={editing.address || ''} disabled={editBusy}
                  onChange={(e) => setEditing((p) => ({ ...p, address: e.target.value }))}
                />
              </div>
              <div className="field">
                <label htmlFor="editBranchTotal">{t('react.th.total_resources')}</label>
                <input
                  id="editBranchTotal" type="number" min="1" value={editing.total_resources} disabled={editBusy}
                  onChange={(e) => setEditing((p) => ({ ...p, total_resources: e.target.value }))}
                />
                <small className="field-hint">{t('restaurant.hint.branch_resources')}</small>
              </div>
              <div className="field">
                <label htmlFor="editBranchStatus">{t('shared.status')}</label>
                <select
                  id="editBranchStatus" value={editing.status} disabled={editBusy}
                  onChange={(e) => setEditing((p) => ({ ...p, status: e.target.value }))}
                >
                  <option value="ACTIVE">{t('shared.active')}</option>
                  <option value="INACTIVE">{t('shared.inactive')}</option>
                </select>
              </div>
            </div>
            {editError ? <ErrorBox>{editError}</ErrorBox> : null}
            <div className="modal-actions">
              <button type="button" className="secondary-action" disabled={editBusy} onClick={() => setEditing(null)}>
                {t('shared.cancel')}
              </button>
              <button type="button" className="primary-btn" disabled={editBusy} onClick={saveEdit}>
                {editBusy ? t('shared.loading') : t('shared.save_changes')}
              </button>
            </div>
          </>
        ) : null}
      </Modal>

    </>
  );
}

