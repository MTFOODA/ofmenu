/**
 * src/pages/customer/RestaurantSelectPage.jsx
 * ---------------------------------------------------------------------------
 * Restaurant Selection — migrated from restaurant-select/restaurant-select.js.
 * Loads active restaurants from the backend API.
 */
import { useEffect, useState } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { API } from '../../api/endpoints.js';
import { useAuth } from '../../context/AuthContext.jsx';
import { useI18n, T } from '../../context/I18nContext.jsx';
import { Loading, ErrorBox, EmptyState } from '../../components/states.jsx';
import { useCustomer } from '../../context/CustomerContext.jsx';

export default function RestaurantSelectPage() {
  const { t, biz } = useI18n();
  const { logout } = useAuth();
  const navigate = useNavigate();
  const { selectRestaurant } = useCustomer();
  const [restaurants, setRestaurants] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    (async () => {
      try {
        const res = await API.me();
        if (!res.user || res.user.user_type !== 'customer') {
          navigate('/login');
          return;
        }
        const data = await API.listRestaurants();
        setRestaurants((data && data.restaurants) || []);
      } catch (e) {
        if (e.status === 401) { navigate('/login'); return; }
        setError(e.message || t('shared.failed_load'));
        setRestaurants([]);
      }
    })();
  }, [navigate, t]);

  const handleSelect = (restaurant) => {
    const name = biz(restaurant, 'restaurant_name');
    selectRestaurant(restaurant.id, name);
    // Go to branch selection
    navigate(`/customer/branches?restaurant=${restaurant.id}`);
  };

  const handleLogout = async () => {
    await logout();
    navigate('/login?logged_out=1');
  };

  return (
    <main className="select-shell">
      <div className="select-header">
        <div className="select-brand-icon">🍴</div>
        <h1><T k="customer.title.restaurant_select" /></h1>
        <p className="select-subtitle"><T k="customer.subtitle.restaurant_select" /></p>
      </div>

      <div id="restaurantGrid" className="restaurant-grid">
        {!restaurants && !error ? <Loading /> : null}
        {error ? <ErrorBox>{error}</ErrorBox> : null}
        {restaurants && restaurants.length === 0 ? (
          <EmptyState><T k="customer.empty.no_restaurants" /></EmptyState>
        ) : null}
        {restaurants ? restaurants.map((r) => (
          <article key={r.id} className="restaurant-card">
            <div className="restaurant-logo">🍴</div>
            <h3>{biz(r, 'restaurant_name')}</h3>
            <button className="select-btn" onClick={() => handleSelect(r)}>
              <T k="customer.btn.select_restaurant" />
            </button>
          </article>
        )) : null}
      </div>

      <p className="select-footer-note">
        <a
          href="/login?logged_out=1"
          onClick={(e) => {
            e.preventDefault();
            handleLogout();
          }}
        >
          <T k="shared.logout" />
        </a>
      </p>
    </main>
  );
}
