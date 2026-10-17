/**
 * BranchMenuPreviewPage.jsx
 * BRANCH_USER: preview the customer-facing menu for this branch.
 * READ-ONLY. Mirrors branch-menu-preview/branch-menu-preview.js
 */
import { useState, useEffect, useCallback } from 'react';
import { API } from '../../api/endpoints.js';
import { useAuth } from '../../context/AuthContext.jsx';
import { useI18n } from '../../context/I18nContext.jsx';
import MenuCard from '../../components/MenuCard.jsx';
import { ErrorBox, Loading, EmptyState } from '../../components/states.jsx';


export default function BranchMenuPreviewPage() {
  const { user } = useAuth();
  const { t, biz, language } = useI18n();
  const rid = user?.restaurant_id;
  const bid = user?.branch_id;
  const [menu, setMenu] = useState(null);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('All');
  const [error, setError] = useState(null);

  const loadMenu = useCallback(async () => {
    if (!rid || !bid) {
      setError(t('react.no_branch_assigned'));
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const data = await API.getBranchMenuPreview(rid, bid);
      setMenu(data);
    } catch (e) {
      setError(e.message || t('shared.error'));
    } finally {
      setLoading(false);
    }
  }, [rid, bid, t]);

  useEffect(() => {
    loadMenu();
  }, [loadMenu]);

  const categories = ['All', ...((menu?.categories || []).map((c) => biz(c, 'category_name')))];

  const filteredItems = (() => {
    if (!menu) return [];
    let items = [];
    menu.categories.forEach((category) => {
      category.items.forEach((item) => {
        items.push({ ...item, category_name: biz(category, 'category_name') });
      });
    });

    if (categoryFilter !== 'All') {
      items = items.filter((item) => item.category_name === categoryFilter);
    }

    if (search.trim()) {
      // Bilingual search (Phase 7): match either the Arabic or the English value.
      const searchLower = search.toLowerCase();
      items = items.filter((item) =>
        biz(item, 'item_name').toLowerCase().includes(searchLower) ||
        biz(item, 'description').toLowerCase().includes(searchLower)
      );
    }

    return items;
  })();

  const renderCategoryButtons = (activeCategory) => {
    const catButtons = categories.map((category) => (
      <button
        key={category}
        className={`category-btn ${category === activeCategory ? 'active' : ''}`}
        onClick={() => setCategoryFilter(category)}
      >
        {category}
      </button>
    ));
    return catButtons;
  };

  return (
    <>
      <div className="page-header">
        <h1>{t('branch.page.menu_preview')}</h1>
      </div>

      {loading && (
        <div className="loading-state">
          <span className="spinner"></span>
          {t('shared.loading')}
        </div>
      )}

      {error && (
        <ErrorBox>{error}</ErrorBox>
      )}

      {menu && (
        <section className="restaurant-banner">
          <h1>{menu.restaurant ? biz(menu.restaurant, 'restaurant_name') : t('shared.loading')}</h1>
          <p>{menu.info ? biz(menu.info, 'description') : ''}</p>
        </section>
      )}

      {menu && (
        <div className="menu-toolbar">
          <div className="search-box">
            <input
              type="search"
              placeholder={t('shared.search')}
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
        </div>
      )}

      {menu && (
        <div id="categoryFilter" className="category-filter">
          {renderCategoryButtons(categoryFilter)}
        </div>
      )}

      <div id="menuGrid" className="menu-grid">
        {loading ? (
          <Loading />
        ) : filteredItems.length === 0 ? (
          <EmptyState>{t('react.no_matching_items')}</EmptyState>
        ) : (
          filteredItems.map((item) => (
            <MenuCard
              key={item.id}
              item={item}
              image={item.image}
              price={item.price}
              lang={language}
            />
          ))
        )}
      </div>

      {!loading && !error && filteredItems.length === 0 && (
        <EmptyState>{t('react.no_matching_items')}</EmptyState>
      )}
    </>
  );
}
