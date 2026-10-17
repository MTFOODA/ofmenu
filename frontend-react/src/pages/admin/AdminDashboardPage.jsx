/**
 * src/pages/admin/AdminDashboardPage.jsx
 * ---------------------------------------------------------------------------
 * React port of admin/admin_dashboard/admin.html — Admin home section.
 * Now used as the index route inside AdminLayout (nested SPA).
 * • ADMIN-only guard (RequireRole via AdminLayout).
 * • 4 live PostgreSQL stat cards (GET /admin/dashboard/stats).
 * • Recent restaurants preview (GET /admin/restaurants) — rows link to
 *   the React restaurant details page.
 */
import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Loading, ErrorBox, EmptyState } from '../../components/states.jsx';
import { API } from '../../api/endpoints.js';
import { useI18n } from '../../context/I18nContext.jsx';
import { StatusBadge } from '../../components/ui.jsx';

export default function AdminDashboardPage() {
  const { t, biz } = useI18n();
  const [stats, setStats] = useState(null);
  const [recent, setRecent] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    let alive = true;
    (async () => {
      try {
        const data = await API.adminStats();
        if (alive) setStats((data && data.stats) || {});
      } catch (e) {
        if (alive) setError(`${t('admin.stat.load_failed')} ${e.message || ''}`);
      }
      try {
        const data = await API.adminListRestaurants();
        if (alive) setRecent((data && data.restaurants) || []);
      } catch (e) {
        if (alive) setRecent({ error: e.message || t('admin.msg.failed_load_restaurants') });
      }
    })();
    return () => { alive = false; };
  }, [t]);

  const cards = stats ? [
    { label: t('admin.stat.restaurants'), value: stats.restaurants || 0, icon: '🏢', to: '/admin/restaurants' },
    { label: t('admin.stat.users'), value: stats.users || 0, icon: '👥', to: '/admin/users' },
    { label: t('admin.stat.admins'), value: stats.admins || 0, icon: '🛡️', to: '/admin/admins' },
    { label: t('admin.stat.customers'), value: stats.customers || 0, icon: '🧑‍🦱', to: '/admin/customers' }
  ] : null;

  return (
    <>
      <div className="page-title-row">
        <h1>{t('admin.page.dashboard')}</h1>
      </div>

      {/* Statistics cards */}
      <div className="stats-grid">
        {!stats && !error ? <Loading labelKey="admin.stat.loading" /> : null}
        {error ? <ErrorBox>{error}</ErrorBox> : null}
        {cards ? cards.map((c) => (
          <Link key={c.label} to={c.to} className="stat-card" role="button">
            <span className="stat-icon" aria-hidden="true">{c.icon}</span>
            <span className="stat-label">{c.label}</span>
            <span className="stat-value">{c.value}</span>
          </Link>
        )) : null}
      </div>

      {/* Recent restaurants */}
      <div className="admin-section">
        <h2>{t('admin.section.recent_restaurants')}</h2>
        <div id="adminRecentRestaurants">
          {recent === null ? <Loading /> : null}
          {recent && recent.error ? <ErrorBox>{recent.error}</ErrorBox> : null}
          {Array.isArray(recent) && recent.length === 0 ? (
            <EmptyState>
              <p>{t('admin.empty.no_restaurants')}</p>
              <Link className="btn btn-primary" to="/admin/restaurants" style={{ marginTop: 8 }}>
                {t('admin.btn.go_restaurants')}
              </Link>
            </EmptyState>
          ) : null}
          {Array.isArray(recent) && recent.length > 0 ? recent.slice(0, 5).map((r) => (
            <Link
              key={r.id}
              className="admin-row clickable"
              to={`/admin/restaurants/${r.id}`}
            >
              <strong>{biz(r, 'restaurant_name')}</strong>
              <StatusBadge status={r.status} />
              <span>{t('admin.msg.id')} {r.id}</span>
              <span className="text-muted">{t('admin.msg.primary')} {r.primary_username || '—'}</span>
              <span className="text-muted">
                {t('admin.msg.users_branches')} {r.user_count} · {t('admin.msg.branches')} {r.branch_count}
              </span>
            </Link>
          )) : null}
        </div>
      </div>
    </>
  );
}
