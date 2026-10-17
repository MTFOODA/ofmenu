/**
 * src/pages/customer/ResourceSelectPage.jsx
 * ---------------------------------------------------------------------------
 * Resource (table) Selection — cinema-style seat picker.
 */
import { useEffect, useState, useCallback } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { API } from '../../api/endpoints.js';
import { useI18n, T } from '../../context/I18nContext.jsx';
import { Loading, ErrorBox, EmptyState } from '../../components/states.jsx';
import { useCustomer } from '../../context/CustomerContext.jsx';

const resourceTypeLabel = (type) => (type || 'TABLE').toUpperCase();

export default function ResourceSelectPage() {
  const { t, biz } = useI18n();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const { selectResource } = useCustomer();
  const [resources, setResources] = useState(null);
  const [contextLabel, setContextLabel] = useState('');
  const [error, setError] = useState('');
  const [reserving, setReserving] = useState(false);

  const restaurantId = Number(searchParams.get('restaurant'));
  const branchId = Number(searchParams.get('branch'));

  const loadResources = useCallback(async () => {
    try {
      const restaurantRes = await API.getRestaurant(restaurantId);
      const branchesRes = await API.listBranches(restaurantId);
      const branch = (branchesRes.branches || []).find((b) => Number(b.id) === branchId);
      setContextLabel(`${biz(restaurantRes.restaurant, 'restaurant_name')} • ${branch ? biz(branch, 'branch_name') : t('shared.branches')}`);
      const res = await API.getTables(branchId);
      setResources((res && res.tables) || []);
    } catch (e) {
      setError(e.message || t('shared.failed_load'));
      setResources([]);
    }
  }, [restaurantId, branchId, t, biz]);

  useEffect(() => {
    if (!restaurantId || !branchId) { setError(t('customer.error.no_context')); return; }
    (async () => {
      try {
        const me = await API.me();
        if (!me.user || me.user.user_type !== 'customer') { navigate('/login'); return; }
        await loadResources();
      } catch { navigate('/login'); }
    })();
  }, [restaurantId, branchId, navigate, loadResources, t]);

  const handleSelect = async (resourceId) => {
    if (reserving || !resourceId) return;
    setReserving(true); setError('');
    try {
      await API.reserveResource(resourceId);
      try { await API.customerCreateSession({ restaurant_id: restaurantId, branch_id: branchId, resource_id: resourceId }); } catch { /* non-fatal */ }
      const res = resources.find((r) => Number(r.id) === Number(resourceId));
      selectResource(resourceId, res ? resourceTypeLabel(res.resource_type) : 'TABLE', res ? res.resource_number : null);
      navigate(`/customer/menu?restaurant=${restaurantId}&branch=${branchId}&resource=${resourceId}`);
    } catch (e) {
      setError(e.message || t('customer.error.reservation_failed'));
      setReserving(false);
      await loadResources();
    }
  };

  const tables = (resources || []).filter((r) => resourceTypeLabel(r.resource_type) === 'TABLE');

  return (
    <main className="select-shell">
      <div className="page-header resource-header"><div>
        <h1><T k="customer.select.resource_title" /></h1>
        <p className="select-subtitle">{contextLabel || <T k="customer.select.resource_loading" />}</p>
      </div></div>
      {!resources && !error ? <Loading /> : null}
      {error ? <div style={{ padding: '0 20px' }}><ErrorBox>{error}</ErrorBox></div> : null}
      {resources && resources.length === 0 ? <EmptyState><T k="customer.empty.no_resources" /></EmptyState> : null}
      {resources && resources.length > 0 ? (
        <>
          {tables.length > 0 ? <section className="resource-section"><h2><T k="customer.select.tables" /></h2><div className="seat-grid">{tables.map((res) => {
            const type = resourceTypeLabel(res.resource_type);
            const isOccupied = res.occupancy === 'OCCUPIED' && !res.reserved_by_me;
            const stateClass = isOccupied ? 'occupied' : (res.reserved_by_me ? 'selected' : 'available');
            return <button key={res.id} type="button" className={`seat-tile ${stateClass}`} disabled={isOccupied || reserving} onClick={() => handleSelect(res.id)}><img className="seat-icon" src="/images/table.png" alt={type} /><span className="seat-type">{type}</span><span className="seat-number">{res.resource_number}</span>{isOccupied ? <span className="seat-status">{t('customer.select.occupied')}</span> : null}</button>;
          })}</div></section> : null}
        </>
      ) : null}
      <div className="resource-legend">
        <span className="legend-item"><span className="legend-dot available" /> <T k="customer.select.available" /></span>
        <span className="legend-item"><span className="legend-dot selected" /> <T k="customer.select.selected" /></span>
        <span className="legend-item"><span className="legend-dot occupied" /> <T k="customer.select.occupied" /></span>
      </div>
    </main>
  );
}
