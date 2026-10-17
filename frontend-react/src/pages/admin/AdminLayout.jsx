/**
 * src/pages/admin/AdminLayout.jsx
 * ---------------------------------------------------------------------------
 * Admin SPA shell: persistent header/sidebar with nested React Router routes.
 * All admin sections are now internal React routes (no legacy page reloads).
 * Guard: ADMIN only.
 */
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext.jsx';
import { useI18n, T } from '../../context/I18nContext.jsx';
import ThemeToggle from '../../components/ThemeToggle.jsx';
import LanguageToggle from '../../components/LanguageToggle.jsx';
import { RequireRole } from '../../routes/guards.jsx';

export const ADMIN_NAV = [
  { id: 'dashboard', labelKey: 'admin.nav.dashboard', icon: '📊', to: '/admin', end: true },
  { id: 'restaurants', labelKey: 'admin.nav.restaurants', icon: '🏢', to: '/admin/restaurants' },
  { id: 'history', labelKey: 'admin.nav.history', icon: '🗃️', to: '/admin/history' },
  { id: 'admins', labelKey: 'admin.nav.admins', icon: '🛡️', to: '/admin/admins' },
  { id: 'users', labelKey: 'admin.nav.users', icon: '👥', to: '/admin/users' },
  { id: 'info', labelKey: 'admin.nav.info', icon: 'ℹ️', to: '/admin/info' },
];

function AdminShell() {
  const { user, logout } = useAuth();
  const { t } = useI18n();
  const navigate = useNavigate();

  const handleLogout = async () => {
    await logout();
    navigate('/login?logged_out=1');
  };

  return (
    <>
      <header className="site-header">
        <div className="container header-flex">
          <Link to="/admin" className="header-brand">
            🍽️ <T k="admin.sidebar_brand" />
          </Link>
          <nav className="header-nav">
            <LanguageToggle />
            <ThemeToggle />
            <span className="header-user">{user?.username || ''}</span>
            <button type="button" className="btn btn-ghost btn-sm" onClick={handleLogout}>
              <T k="shared.logout" />
            </button>
          </nav>
        </div>
      </header>

      <main className="admin-layout">
        <aside className="admin-sidebar">
          <div className="sidebar-brand"><T k="admin.sidebar_brand" /></div>
          {ADMIN_NAV.map((item) => (
            <NavLink
              key={item.id}
              to={item.to}
              end={item.end}
              className={({ isActive }) => `admin-nav-link${isActive ? ' active' : ''}`}
            >
              {item.icon ? `${item.icon} ` : ''}{t(item.labelKey)}
            </NavLink>
          ))}
        </aside>
        <section className="admin-main">
          <Outlet />
        </section>
      </main>
    </>
  );
}

export default function AdminLayout() {
  return (
    <RequireRole roles={[(u) => u.user_type === 'admin']}>
      <AdminShell />
    </RequireRole>
  );
}
