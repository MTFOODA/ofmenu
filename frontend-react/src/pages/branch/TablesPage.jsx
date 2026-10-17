/**
 * TablesPage.jsx
 * BRANCH_USER: configure tables for this branch.
 */
import { useState, useEffect, useCallback } from 'react';
import { API } from '../../api/endpoints.js';
import { useAuth } from '../../context/AuthContext.jsx';
import { useI18n } from '../../context/I18nContext.jsx';
import { useToast } from '../../context/ToastContext.jsx';
import { Flash } from '../../components/Modal.jsx';
import { Loading, EmptyState } from '../../components/states.jsx';

export default function TablesPage() {
  const { user } = useAuth();
  const { t, tf } = useI18n();
  const bid = user?.branch_id;
  const [numTables, setNumTables] = useState(0);
  const [totalResources, setTotalResources] = useState(0);
  const [configLoading, setConfigLoading] = useState(true);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [tables, setTables] = useState([]);
  const [saving, setSaving] = useState(false);
  const [msg, setMsgRaw] = useState({ message: '', type: '' });
  const { showToast } = useToast();
  const setMsg = (m) => {
    setMsgRaw(m);
    if (m && m.message) showToast(m.message, null, m.type || 'info');
  };

  const loadConfig = useCallback(async () => {
    if (!bid) return;
    setConfigLoading(true);
    try {
      const res = await API.getTableConfig(bid);
      const cfg = (res && res.config) || {};
      setNumTables(cfg.num_tables || 0);
      setTotalResources(Number(cfg.total_resources || 0));
    } catch (e) {
      setMsg({ message: e.message || t('shared.error'), type: 'error' });
    } finally {
      setConfigLoading(false);
    }
  }, [bid, t, setMsg]);

  useEffect(() => {
    loadConfig();
  }, [loadConfig]);

  const renderPreview = useCallback(async () => {
    if (!bid) return;
    setPreviewLoading(true);
    try {
      const res = await API.getTables(bid);
      // Tables only — any legacy CHAIR rows are ignored by this feature.
      const tbls = ((res && res.tables) || []).filter(
        (x) => (x.resource_type || 'TABLE').toUpperCase() === 'TABLE'
      );
      setTables(tbls);
    } catch (e) {
      setMsg({ message: e.message || t('shared.error'), type: 'error' });
    } finally {
      setPreviewLoading(false);
    }
  }, [bid, t, setMsg]);

  const updateAllocationFeedback = () => {
    if (totalResources <= 0) {
      return (
        <div className="text-muted error-text">
          {t('react.no_allocation')}
        </div>
      );
    }

    const used = Number(numTables || 0);
    const remaining = totalResources - used;
    const hint = tf('react.allocation_used', [numTables, used, totalResources]);

    if (used > totalResources) {
      const excess = Math.abs(remaining);
      const message = tf('react.allocation_exceeds', [excess]);
      return (
        <div className="error-text">
          {message}
        </div>
      );
    }

    return (
      <div className="text-muted">
        {hint}
      </div>
    );
  };

  const saveInventory = async () => {
    if (!bid) return;
    const tablesVal = Math.max(0, parseInt(numTables, 10) || 0);
    if (tablesVal > totalResources && totalResources > 0) {
      setMsg({ message: tf('react.allocation_exceeds', [tablesVal - totalResources]), type: 'error' });
      return;
    }
    setSaving(true);
    try {
      await API.configureTables(bid, { num_tables: tablesVal });
      setMsg({ message: t('shared.inventory_saved'), type: 'success' });
      await loadConfig();
      await renderPreview();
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
        <h1>{t('shared.tables')}</h1>
      </div>
      <Flash message={msg.message} type={msg.type} />

      <div className="admin-section">
        <h2>{t('tables.config_title')}</h2>
        {configLoading ? (
          <Loading />
        ) : (
          <div className="admin-form">
            <div className="form-row">
              <label className="field-label" htmlFor="numTables">{t('tables.number_of_tables')}</label>
              <input
                id="numTables"
                type="number"
                min="0"
                value={numTables}
                disabled={saving}
                onChange={(e) => setNumTables(e.target.value)}
              />
            </div>
          </div>
        )}
      </div>

      {totalResources > 0 && (
        <div className="admin-section">
          <h2>{t('tables.allocation')} ({totalResources} {t('tables.total_allocated')})</h2>
          {updateAllocationFeedback()}
        </div>
      )}

      <div className="form-actions">
        <button
          type="button"
          className="btn btn-primary"
          disabled={saving || configLoading}
          onClick={saveInventory}
        >
          {saving ? t('shared.loading') : t('tables.save_inventory')}
        </button>
      </div>

      <div className="admin-section">
        <h2>{t('react.available_items')}</h2>
        {previewLoading ? (
          <Loading />
        ) : tables.length === 0 ? (
          <EmptyState>{t('react.no_tables_configured')}</EmptyState>
        ) : (
          <div className="chart-grid">
            {tables.map((table) => (
              <div key={table.id} className="inventory-card small">
                <img src="/images/table.png" alt={table.resource_number} />
                <span>{table.resource_number}</span>
                <span className={`status-pill ${table.status === 'ACTIVE' ? 'ACTIVE' : 'INACTIVE'}`}>{table.status}</span>
              </div>
            ))}
          </div>
        )}
      </div>
    </>
  );
}
