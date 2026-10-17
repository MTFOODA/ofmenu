/**
 * MenuCard.jsx - Reusable card for displaying a menu item.
 * Phase 6: image is optional (no /uploads/placeholder.png dependency).
 */
import './MenuCard.css';
import { useI18n } from '../context/I18nContext.jsx';

/**
 * MenuCard.jsx - Reusable card for displaying a menu item.
 * Phase 6: image is optional (no /uploads/placeholder.png dependency).
 * Phase 7: name/description come from the DB bilingual fields, selected by
 * the account's language (falls back to the legacy single-language value).
 */
export default function MenuCard({ item, image, price, lang }) {
  const { biz } = useI18n();
  const name = biz(item, 'item_name');
  const description = biz(item, 'description');
  return (
    <article className="menu-card" dir={lang === 'ar' ? 'rtl' : 'ltr'}>
      {image ? <img src={image} alt={name} loading="lazy" /> : null}
      <div className="card-body">
        <h3>{name}</h3>
        <p>{description}</p>
        <div className="card-meta">
          <span className="price-tag">{price} {lang === 'ar' ? 'جنيه' : 'EGP'}</span>
        </div>
      </div>
    </article>
  );
}
