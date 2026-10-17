/**
 * src/pages/customer/BranchSelectPage.jsx
 * ---------------------------------------------------------------------------
 * Branch Selection — migrated from branch-select/branch-select.js.
 * Loads restaurant branches. If only 1 branch, auto-redirects to resource
 * selection. If multiple, shows selection cards.
 */
import { useEffect, useState } from 'react';
import { useNavigate, useSearchParams, Link } from 'react-router-dom';
import { API } from '../../api/endpoints.js';
import { useI18n, T } from '../../context/I18nContext.jsx';
import { Loading, ErrorBox, EmptyState } from '../../components/states.jsx';
import { useCustomer } from '../../context/CustomerContext.jsx';

export default function BranchSelectPage() {
  const { t, biz } = useI18n();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const { selectBranch } = useCustomer();
  const [restaurantName, setRestaurantName] = useState('');
  const [branches, setBranches] = useState(null);
  const [error, setError] = useState('');

  const restaurantId = Number(searchParams.get('restaurant'));

  useEffect(() => {
    if (!restaurantId) {
      setError(t('customer.error.no_restaurant'));
      return;
    }
    (async () => {
      try {
        const restaurantRes = await API.getRestaurant(restaurantId);
        setRestaurantName(biz(restaurantRes.restaurant, 'restaurant_name'));
        const branchesRes = await API.listBranches(restaurantId);
        const list = (branchesRes && branchesRes.branches) || [];
        setBranches(list);
        // Auto-redirect if only 1 branch
        if (list.length === 1) {
          const branch = list[0];
          selectBranch(branch.id, biz(branch, 'branch_name'));
          navigate(`/customer/resources?restaurant=${restaurantId}&branch=${branch.id}`);
        }
      } catch (e) {
        setError(e.message || t('shared.failed_load'));
        setBranches([]);
      }
    })();
  }, [restaurantId, navigate, selectBranch, biz, t]);

  const handleSelect = (branch) => {
    selectBranch(branch.id, biz(branch, 'branch_name'));
    navigate(`/customer/resources?restaurant=${restaurantId}&branch=${branch.id}`);
  };

  return (
    <main className="select-shell">
      <div className="select-header">
        <div className="select-brand-icon">🏬</div>
        <h1><T k="customer.select.branch" /></h1>
        <p className="select-subtitle">{restaurantName}</p>
      </div>

      <div id="branchList" className="restaurant-grid">
        {!branches && !error ? <Loading /> : null}
        {error ? <ErrorBox>{error}</ErrorBox> : null}
        {branches && branches.length === 0 ? (
          <EmptyState><T k="customer.empty.no_branches" /></EmptyState>
        ) : null}
        {branches && branches.length > 1 ? branches.map((b) => (
          <article key={b.id} className="restaurant-card" onClick={() => handleSelect(b)} style={{ cursor: 'pointer' }}>
            <div className="restaurant-logo">🏬</div>
            <h3>{biz(b, 'branch_name')}</h3>
            {b.address ? <p className="restaurant-id">{b.address}</p> : null}
            <span className="select-btn"><T k="customer.btn.select_branch" /></span>
          </article>
        )) : null}
      </div>

      <p className="select-footer-note">
        <Link to="/customer"><T k="customer.select.back_restaurants" /></Link>
      </p>
    </main>
  );
}
