/**
 * src/pages/customer/CustomerLayout.jsx
 * ---------------------------------------------------------------------------
 * Customer-facing layout — minimal header with brand + logout.
 * Used for the entire customer ordering journey.
 */
import { Link, useNavigate, Outlet } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext.jsx';
import { useI18n, T } from '../../context/I18nContext.jsx';

export default function CustomerLayout() {
  const { user, logout } = useAuth();
  const { t } = useI18n();
  const navigate = useNavigate();

  const handleLogout = async () => {
    await logout();
    navigate('/login?logged_out=1');
  };

  return (
    <>
      <header className="topbar">
        <div className="container nav-shell">
          <Link to="/customer" className="brand-link">
            🍽 <span><T k="customer.sidebar_brand" /></span>
          </Link>
          <nav className="site-nav">
            <span className="header-user" style={{ marginRight: 12 }}>{user?.username || ''}</span>
            <button type="button" className="btn btn-ghost btn-sm" onClick={handleLogout}>
              <T k="shared.logout" />
            </button>
          </nav>
        </div>
      </header>
      <Outlet />
    </>
  );
}
