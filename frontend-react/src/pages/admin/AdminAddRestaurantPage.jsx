/**
 * src/pages/admin/AdminAddRestaurantPage.jsx
 * ---------------------------------------------------------------------------
 * Add Restaurant — migrated from admin/add-restaurant/add-restaurant.js.
 * Creates a restaurant + its primary user via /api/admin/restaurants.
 */
import { useState } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { API } from '../../api/endpoints.js';
import { useI18n } from '../../context/I18nContext.jsx';
import { useToast } from '../../context/ToastContext.jsx';
import { ErrorBox, SuccessBox } from '../../components/states.jsx';
import { isStrongPassword } from '../../utils/validation.js';

export default function AdminAddRestaurantPage() {
  const { t } = useI18n();
  const { showToast } = useToast();
  const navigate = useNavigate();
  const [form, setForm] = useState({ restaurant_name_ar: '', restaurant_name_en: '', username: '', password: '', confirm_password: '', address: '', phone: '', vat_percentage: '' });
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [busy, setBusy] = useState(false);

  const update = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setSuccess('');

    if (form.password !== form.confirm_password) {
      setError(t('admin.msg.passwords_mismatch'));
      return;
    }
    if (!isStrongPassword(form.password)) {
      setError(t('shared.password_rule'));
      return;
    }
    // Bilingual restaurant name: BOTH languages are required (Phase 7).
    if (!form.restaurant_name_ar.trim()) {
      setError(t('biz.error.name_ar_required'));
      return;
    }
    if (!form.restaurant_name_en.trim()) {
      setError(t('biz.error.name_en_required'));
      return;
    }

    setBusy(true);
    try {
      const payload = { ...form };
      delete payload.confirm_password;
      if (payload.vat_percentage === '' || payload.vat_percentage === undefined) {
        delete payload.vat_percentage;
      } else {
        payload.vat_percentage = parseFloat(payload.vat_percentage);
      }
      await API.createRestaurant(payload);
      setSuccess(t('react.created_success')); showToast(t('react.created_success'), null, 'success');
      setTimeout(() => navigate('/admin/restaurants'), 900);
    } catch (err) {
      const emsg = err.message || t('shared.error'); setError(emsg); showToast(emsg, null, 'error');
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <div className="page-title-row">
        <h1>{t('admin.page.add_restaurant')}</h1>
        <Link className="btn btn-ghost" to="/admin/restaurants">
          ← {t('admin.btn.back_restaurants')}
        </Link>
      </div>
      <div className="admin-section">
        <h2>{t('admin.section.new_restaurant')}</h2>
        <form className="form-grid" onSubmit={handleSubmit}>
          <div className="form-row">
            <div className="field">
              <label>{t('biz.name_ar')}</label>
              <input type="text" dir="rtl" required value={form.restaurant_name_ar} onChange={update('restaurant_name_ar')} />
            </div>
            <div className="field">
              <label>{t('biz.name_en')}</label>
              <input type="text" dir="ltr" required value={form.restaurant_name_en} onChange={update('restaurant_name_en')} />
            </div>
            <div className="field">
              <label>{t('shared.username')}</label>
              <input type="text" required autoComplete="off" value={form.username} onChange={update('username')} />
            </div>
            <div className="field">
              <label>{t('shared.password')}</label>
              <input type="password" required minLength={6} value={form.password} onChange={update('password')} />
            </div>
            <div className="field">
              <label>{t('shared.confirm_password')}</label>
              <input type="password" required minLength={6} value={form.confirm_password} onChange={update('confirm_password')} />
            </div>
            <div className="field">
              <label>{t('restaurant.label.address')}</label>
              <input type="text" value={form.address} onChange={update('address')} />
            </div>
            <div className="field">
              <label>{t('restaurant.label.phone')}</label>
              <input type="text" value={form.phone} onChange={update('phone')} />
            </div>
            <div className="field">
              <label>{t('restaurant.label.vat')}</label>
              <input type="number" step="0.01" value={form.vat_percentage} onChange={update('vat_percentage')} />
            </div>
          </div>
          {error ? <ErrorBox>{error}</ErrorBox> : null}
          {success ? <SuccessBox>{success}</SuccessBox> : null}
          <div className="form-actions">
            <button type="submit" className="btn btn-primary" disabled={busy}>
              {busy ? t('shared.loading') : t('admin.btn.create')}
            </button>
            <Link to="/admin/restaurants" className="btn btn-ghost">{t('shared.cancel')}</Link>
          </div>
        </form>
      </div>
    </>
  );
}
