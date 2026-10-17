/**
 * src/components/DashboardLayout.jsx
 * ---------------------------------------------------------------------------
 * Shared dashboard chrome for the Admin / Restaurant / Branch panels — the
 * React port of the legacy header + sidebar shells (admin-context.js,
 * dashboard.js, branch-dashboard.js sidebars).
 *
 * Used as a LAYOUT ROUTE: children is an <Outlet/>; sidebar links are React
 * Router <NavLink>s so section navigation is pure SPA (no page reloads).
 *
 * Includes the language and theme toggles + logout. Auth pages (login/register)
 * intentionally do NOT use this layout, so they never show the toggles —
 * matching the legacy page-scoped exclusion.
 *
 * Nav items: { id, labelKey, icon?, to (React route), end? }
 */
import { NavLink, Link, Outlet, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext.jsx';
import { useI18n, T } from '../context/I18nContext.jsx';
import ThemeToggle from './ThemeToggle.jsx';
import LanguageToggle from './LanguageToggle.jsx';

function formatDateLong() {
  try {
    return new Date().toLocaleString(undefined, {
      month: 'short', day: 'numeric', year: 'numeric',
      hour: '2-digit', minute: '2-digit'
    });
  } catch {
    return '';
  }
}

export default function DashboardLayout({ brandKey, nav, children }) {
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
          <Link to={nav[0]?.to || '#'} className="header-brand">
            🍽️ <T k={brandKey} />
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
          <div className="sidebar-brand"><T k={brandKey} /></div>
          {nav.map((item) => (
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
          {children || <Outlet />}
        </section>
      </main>
    </>
  );
}

export { formatDateLong };
