/**
 * src/components/LanguageToggle.jsx
 * React port of the legacy language toggle (i18n-core.js button behaviour).
 * Shows the language you would switch TO (EN → "AR", AR → "EN"), persists the
 * choice per authenticated user via PreferencesContext.
 */
import { usePreferences } from '../context/PreferencesContext.jsx';

export default function LanguageToggle() {
  const { language, toggleLanguage } = usePreferences();
  const isAr = language === 'ar';
  return (
    <button
      type="button"
      className="lang-toggle"
      data-lang={language}
      aria-label={isAr ? 'Switch to English' : 'التبديل إلى العربية'}
      title={isAr ? 'Switch to English' : 'التبديل إلى العربية'}
      onClick={toggleLanguage}
    >
      {isAr ? 'EN' : 'AR'}
    </button>
  );
}
