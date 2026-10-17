/**
 * BranchAvailabilityPage.jsx
 * BRANCH_USER: manage which master items are available at this branch.
 * Mirrors branch-availability/branch-availability.js
 */
import { useState, useEffect, useCallback } from 'react';
import { API } from '../../api/endpoints.js';
import { useAuth } from '../../context/AuthContext.jsx';
import { useI18n } from '../../context/I18nContext.jsx';
import { useToast } from '../../context/ToastContext.jsx';
import Modal, { Flash } from '../../components/Modal.jsx';
import { ErrorBox, Loading } from '../../components/states.jsx';

const CATEGORY_SECTION = 'category-section';
const ITEM_GRID = 'item-grid';
const AVAILABILITY_CARD = 'availability-card';
const TOGGLE_ROW = 'toggle-row';

export default function BranchAvailabilityPage() {
  const { user } = useAuth();
  const { t, biz } = useI18n();
  const rid = user?.restaurant_id;
  const bid = user?.branch_id;
  const [categories, setCategories] = useState([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [msg, setMsgRaw] = useState({ message: '', type: '' });
  const { showToast } = useToast();
  const setMsg = (m) => {
    setMsgRaw(m);
    if (m && m.message) showToast(m.message, null, m.type || 'info');
  };
  const [availabilityState, setAvailabilityState] = useState({});

  const loadAvailability = useCallback(async () => {
    if (!bid) {
      setCategories([]);
      setAvailabilityState({});
      setLoading(false);
      return;
    }
    setLoading(true);
    try {
      const res = await API.getBranchItems(bid);
      const items = (res && res.items) || [];
      const byCategory = {};
      items.forEach((item) => {
        if (!byCategory[item.category_id]) {
          byCategory[item.category_id] = {
            category_id: item.category_id,
            category_name: item.category_name,
            items: []
          };
        }
        byCategory[item.category_id].items.push(item);
      });
      const newState = {};
      items.forEach((item) => {
        newState[`item_${item.id}`] = item.is_available;
      });
      setCategories(Object.values(byCategory));
      setAvailabilityState(newState);
    } catch (e) {
      setCategories([]);
      setAvailabilityState({});
      setMsg({ message: e.message || t('shared.error'), type: 'error' });
    } finally {
      setLoading(false);
    }
  }, [bid, t, setMsg]);

  useEffect(() => {
    loadAvailability();
  }, [loadAvailability]);

  const handleToggle = (itemId, checked) => {
    setAvailabilityState(prev => ({
      ...prev,
      [`item_${itemId}`]: checked
    }));
  };

  const saveAvailability = async () => {
    if (!bid) return;
    setSaving(true);
    try {
      const updates = Object.entries(availabilityState)
        .filter(([key]) => key.startsWith('item_'))
        .map(([key, isAvailable]) => ({
          item_id: Number(key.replace('item_', '')),
          is_available: isAvailable
        }));
      for (const update of updates) {
        await API.setItemAvailability(update.item_id, {
          branch_id: bid,
          is_available: update.is_available
        });
      }
      setMsg({ message: t('shared.saved'), type: 'success' });
    } catch (e) {
      setMsg({ message: e.message || t('shared.error'), type: 'error' });
    } finally {
      setSaving(false);
    }
  };

  if (!bid) {
    return (
      <div className="empty-state">
        {t('react.no_branch_assigned')}
      </div>
    );
  }

  return (
    <>
      <div className="page-header">
        <h1>{t('shared.branch_availability')}</h1>
      </div>
      <Flash message={msg.message} type={msg.type} />

      <section id="availabilityPanel">
        {loading ? (
          <Loading />
        ) : categories.length === 0 ? (
          <div className="empty-state">
            {t('react.no_master_items')}
          </div>
        ) : (
          categories.map((cat) => (
            <section key={cat.category_id} className={CATEGORY_SECTION}>
              <div className="category-header">
                <h3 data-i18n={biz(cat, 'category_name')}>{biz(cat, 'category_name')}</h3>
              </div>
              <div className={ITEM_GRID}>
                {cat.items.map((item) => (
                  <div key={item.id} className={`management-card ${AVAILABILITY_CARD}`}>
                    <h4>{biz(item, 'item_name')}</h4>
                    <span className="price">{item.price} {t('shared.egp')}</span>
                    <label className={TOGGLE_ROW}>
                      <input
                        type="checkbox"
                        checked={availabilityState[`item_${item.id}`]}
                        onChange={(e) => handleToggle(item.id, e.target.checked)}
                      />
                      {t('react.available_at_branch')}
                    </label>
                  </div>
                ))}
              </div>
            </section>
          ))
        )}
      </section>

      <div className="form-actions">
        <button
          type="button"
          className="primary-btn"
          disabled={saving || loading}
          onClick={saveAvailability}
        >
          {saving ? t('shared.loading') : t('shared.save')}
        </button>
      </div>
      <div id="availabilityStatus" className="success-box" aria-live="polite"></div>
    </>
  );
}
