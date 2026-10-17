/**
 * RestaurantInfoPage.jsx - PRIMARY_USER: view/edit restaurant info + VAT.
 * Mirrors restaurant-info/restaurant-info.html
 */
import { useState, useEffect, useCallback } from 'react';
import { API } from '../../api/endpoints.js';
import { useAuth } from '../../context/AuthContext.jsx';
import { useI18n } from '../../context/I18nContext.jsx';
import { useToast } from '../../context/ToastContext.jsx';
import Modal, { Flash } from '../../components/Modal.jsx';
import { ErrorBox, SuccessBox, Loading } from '../../components/states.jsx';

export default function RestaurantInfoPage() {
  const { user } = useAuth();
  const { t } = useI18n();
  const rid = user?.restaurant_id;
  const [info, setInfo] = useState(null);
  const [vat, setVat] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [msg, setMsgRaw] = useState({ message: '', type: '' });
  const { showToast } = useToast();
  const setMsg = (m) => {
    setMsgRaw(m);
    if (m && m.message) showToast(m.message, null, m.type || 'info');
  };

  const [form, setForm] = useState({
    restaurant_name: '', description: '', address: '', phone: '',
    whatsapp: '', google_maps: '', opening_hours: '', vat_percentage: ''
  });

  const load = useCallback(async () => {
    if (!rid) return;
    setLoading(true);
    try {
      const [infoRes, vatRes] = await Promise.all([
        API.getInfo(rid),
        API.getVat(rid)
      ]);
      setInfo(infoRes);
      setVat(vatRes);
      setForm({
        restaurant_name: infoRes.restaurant_name || '',
        description: (infoRes.info && infoRes.info.description) || '',
        address: (infoRes.info && infoRes.info.address) || '',
        phone: (infoRes.info && infoRes.info.phone) || '',
        whatsapp: (infoRes.info && infoRes.info.whatsapp) || '',
        google_maps: (infoRes.info && infoRes.info.google_maps) || '',
        opening_hours: (infoRes.info && infoRes.info.opening_hours) || '',
        vat_percentage: (vatRes && vatRes.vat_percentage) ? String(vatRes.vat_percentage) : ''
      });
    } catch (e) { setMsg({ message: e.message || t('shared.error'), type: 'error' }); }
    finally { setLoading(false); }
  }, [rid, t]);
  useEffect(() => { load(); }, [load]);

  const handleChange = (field) => (e) => setForm(f => ({ ...f, [field]: e.target.value }));

  const saveInfo = async () => {
    setSaving(true);
    try {
      const payload = {};
      if (form.description !== undefined) payload.description = form.description;
      if (form.address !== undefined) payload.address = form.address;
      if (form.phone !== undefined) payload.phone = form.phone;
      if (form.whatsapp !== undefined) payload.whatsapp = form.whatsapp;
      if (form.google_maps !== undefined) payload.google_maps = form.google_maps;
      if (form.opening_hours !== undefined) payload.opening_hours = form.opening_hours;
      await API.updateInfo(rid, payload);
      setMsg({ message: t('restaurant.msg.info_updated'), type: 'success' });
      await load();
    } catch (e) { setMsg({ message: e.message || t('restaurant.msg.info_update_failed'), type: 'error' }); }
    finally { setSaving(false); }
  };

  const saveVat = async () => {
    const v = parseFloat(form.vat_percentage);
    if (isNaN(v) || v < 0 || v > 100) {
      setMsg({ message: t('shared.invalid_vat'), type: 'error' });
      return;
    }
    setSaving(true);
    try {
      await API.updateVat(rid, { vat_percentage: v });
      setMsg({ message: t('shared.saved'), type: 'success' });
      await load();
    } catch (e) { setMsg({ message: e.message || t('shared.error'), type: 'error' }); }
    finally { setSaving(false); }
  };

  return (
    <>
      <div className="page-title-row">
        <h1>{t('restaurant.section.restaurant_info')}</h1>
      </div>
      <Flash message={msg.message} type={msg.type} />

      <div className="admin-section">
        <h2>{t('restaurant.section.restaurant_info')}</h2>
        {loading ? <Loading /> : (
          <form className="admin-form" onSubmit={(e) => { e.preventDefault(); saveInfo(); }}>
            <div className="form-grid">
              <div className="field full">
                <label className="field-label" htmlFor="rn">{t('restaurant.label.restaurant_name')}</label>
                <input id="rn" type="text" value={form.restaurant_name} disabled readOnly />
              </div>
              <div className="field full">
                <label className="field-label" htmlFor="desc">{t('restaurant.label.description')}</label>
                <textarea id="desc" rows={3} value={form.description} onChange={handleChange('description')} />
              </div>
              <div className="field full">
                <label className="field-label" htmlFor="addr">{t('restaurant.label.address')}</label>
                <input id="addr" type="text" value={form.address} onChange={handleChange('address')} />
              </div>
              <div className="field">
                <label className="field-label" htmlFor="ph">{t('restaurant.label.phone')}</label>
                <input id="ph" type="text" value={form.phone} onChange={handleChange('phone')} />
              </div>
              <div className="field">
                <label className="field-label" htmlFor="wa">{t('restaurant.label.whatsapp')}</label>
                <input id="wa" type="text" value={form.whatsapp} onChange={handleChange('whatsapp')} />
              </div>
              <div className="field full">
                <label className="field-label" htmlFor="gm">{t('restaurant.label.google_maps')}</label>
                <input id="gm" type="url" value={form.google_maps} onChange={handleChange('google_maps')} />
              </div>
              <div className="field full">
                <label className="field-label" htmlFor="oh">{t('restaurant.label.opening_hours')}</label>
                <input id="oh" type="text" value={form.opening_hours} onChange={handleChange('opening_hours')} />
              </div>
            </div>
            <div className="form-actions">
              <button type="submit" className="btn btn-primary" disabled={saving}>
                {saving ? t('shared.loading') : t('restaurant.btn.save_information')}
              </button>
            </div>
          </form>
        )}
      </div>

      <div className="admin-section">
        <h2>{t('restaurant.label.vat') + ' (' + t('shared.percent') + ')'}</h2>
        {loading ? <Loading /> : (
          <form className="admin-form" onSubmit={(e) => { e.preventDefault(); saveVat(); }}>
            <div className="form-row">
              <label className="field-label" htmlFor="vat">{t('restaurant.label.vat')}</label>
              <input id="vat" type="number" min="0" max="100" step="0.01"
                value={form.vat_percentage} onChange={handleChange('vat_percentage')} />
              <small className="text-muted">{t('shared.egp')}</small>
            </div>
            <div className="form-actions">
              <button type="submit" className="btn btn-primary" disabled={saving}>
                {saving ? t('shared.loading') : t('shared.save')}
              </button>
            </div>
          </form>
        )}
      </div>
    </>
  );
}
