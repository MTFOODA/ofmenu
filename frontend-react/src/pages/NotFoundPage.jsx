/**
 * src/pages/NotFoundPage.jsx
 */
import { Link } from 'react-router-dom';
import { useI18n } from '../context/I18nContext.jsx';

export default function NotFoundPage() {
  const { t } = useI18n();
  return (
    <main className="login-shell">
      <div className="auth-card" style={{ textAlign: 'center' }}>
        <h1 style={{ marginTop: 0 }}>404</h1>
        <p className="demo-note">{t('shared.error')}</p>
        <p><Link to="/">← {t('shared.back')}</Link></p>
      </div>
    </main>
  );
}
