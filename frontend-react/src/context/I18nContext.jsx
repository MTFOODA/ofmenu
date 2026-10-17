/**
 * src/context/I18nContext.jsx
 * ---------------------------------------------------------------------------
 * React i18n layer. The EN/AR dictionaries live in src/i18n/translations.json
 * and src/i18n/extra.json — the single source of truth for both languages.
 *
 * Semantics match the legacy core: t(key) returns the translation for the
 * current language or the key itself when missing. The current language comes
 * from PreferencesContext (per authenticated user, server-persisted).
 */
import { createContext, useContext, useMemo } from 'react';
import translations from '../i18n/translations.json';
import extra from '../i18n/extra.json';
import { usePreferences } from './PreferencesContext.jsx';

const I18nContext = createContext(null);

/* Merge the React-supplementary keys into the legacy dictionaries (legacy
   keys always win if they ever overlap — single translation system). */
const DICTIONARIES = {
  en: { ...extra.en, ...translations.en },
  ar: { ...extra.ar, ...translations.ar }
};

export function I18nProvider({ children }) {
  const { language } = usePreferences();

  const value = useMemo(() => {
    const dict = DICTIONARIES[language] || DICTIONARIES.en;
    const t = (key) => {
      if (!key) return '';
      return dict[key] !== undefined ? dict[key] : key;
    };
    /* t with positional interpolation: tf('key', [a, b]) → %1=a, %2=b */
    const tf = (key, params) => {
      let text = t(key);
      (params || []).forEach((p, i) => {
        text = text.split(`%${i + 1}`).join(String(p));
      });
      return text;
    };
    /* ------------------------------------------------------------------
     * LAYER 2 — user-entered BUSINESS data (Phase 7).
     * Restaurant/category/item/branch/restaurant-info values live in the
     * database as bilingual columns (<field>_ar / <field>_en). `biz` picks
     * the value matching the current account language, falling back to the
     * legacy single-language field and then to the other language so
     * pre-Phase-7 records never render blank.
     * (UI labels — LAYER 1 — keep using t()/T above; never mix the two.)
     * ------------------------------------------------------------------ */
    const biz = (obj, field) => {
      if (!obj) return '';
      const primary = obj[`${field}_${language}`];
      if (primary !== undefined && primary !== null && primary !== '') return primary;
      const legacy = obj[field];
      if (legacy !== undefined && legacy !== null && legacy !== '') return legacy;
      const other = language === 'ar' ? obj[`${field}_en`] : obj[`${field}_ar`];
      return other !== undefined && other !== null ? other : '';
    };
    return { language, t, tf, biz, isRTL: language === 'ar' };
  }, [language]);

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

export function useI18n() {
  const ctx = useContext(I18nContext);
  if (!ctx) throw new Error('useI18n must be used inside <I18nProvider>');
  return ctx;
}

/** Translation component: <T k="shared.logout" /> (re-renders on language change). */
export function T({ k, as: Tag = 'span', ...rest }) {
  const { t } = useI18n();
  return <Tag {...rest}>{t(k)}</Tag>;
}

