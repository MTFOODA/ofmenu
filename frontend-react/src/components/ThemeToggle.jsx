/**
 * src/components/ThemeToggle.jsx
 * React port of the legacy theme toggle (js/theme.js button behaviour).
 * One button, one centralized theme system (PreferencesContext → [data-theme]).
 */
import { usePreferences } from '../context/PreferencesContext.jsx';
import { useI18n } from '../context/I18nContext.jsx';

export default function ThemeToggle() {
  const { theme, toggleTheme } = usePreferences();
  const { t } = useI18n();
  const isDark = theme === 'dark';
  return (
    <button
      type="button"
      className="theme-toggle"
      data-theme={theme}
      aria-label={isDark ? t('shared.theme_to_light') : t('shared.theme_to_dark')}
      title={isDark ? t('shared.theme_to_light') : t('shared.theme_to_dark')}
      onClick={toggleTheme}
    >
      {isDark ? '☀️' : '🌙'}
    </button>
  );
}
