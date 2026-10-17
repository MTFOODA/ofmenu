"""Shared helpers for the Phase 8 item-option system (sizes, add-ons, notes).

Imported by item_routes (restaurant CRUD), menu_routes (customer menu) and
order_routes (server-side validation + price snapshots) so all three read the
same rules from ONE place and can never drift apart.
"""
from app.models import (
    RestaurantItem, RestaurantSize, ItemSize, RestaurantAddOn, ItemAddOn,
)


def effective_size_price(item_size, item):
    """Price charged for an item+size pair.

    Falls back to the parent item's base price when the size has no specific
    price, which keeps pre-Phase-8 behaviour identical.
    """
    if item_size is not None and item_size.price is not None:
        return float(item_size.price)
    return float(item.price or 0)


def serialize_size(size, item_price=None, item=None):
    return {
        'id': size.id,
        'restaurant_id': size.restaurant_id,
        'name_ar': size.name_ar,
        'name_en': size.name_en,
        'display_order': size.display_order,
        'status': size.status,
        'created_at': size.created_at.isoformat() if size.created_at else None,
    }


def serialize_item_size(link):
    """One selectable size of an item, including the ITEM-SPECIFIC price."""
    size = link.size
    return {
        'item_size_id': link.id,
        'size_id': size.id,
        'name_ar': size.name_ar,
        'name_en': size.name_en,
        'price': effective_size_price(link, link.item),
        'has_custom_price': link.price is not None,
        'display_order': link.display_order,
        'status': link.status,
    }


def serialize_add_on(add_on):
    return {
        'id': add_on.id,
        'restaurant_id': add_on.restaurant_id,
        'name_ar': add_on.name_ar,
        'name_en': add_on.name_en,
        'description_ar': add_on.description_ar,
        'description_en': add_on.description_en,
        'price': float(add_on.price or 0),
        'display_order': add_on.display_order,
        'status': add_on.status,
        'created_at': add_on.created_at.isoformat() if add_on.created_at else None,
    }


def serialize_item_add_on(link):
    return {
        'item_add_on_id': link.id,
        'add_on_id': link.add_on_id,
        'name_ar': link.add_on.name_ar,
        'name_en': link.add_on.name_en,
        'description_ar': link.add_on.description_ar,
        'description_en': link.add_on.description_en,
        'price': float(link.add_on.price or 0),
        'display_order': link.display_order,
        'status': link.status,
    }


def active_item_sizes(item):
    """Active size links for an item, ordered for display."""
    links = [l for l in item.item_sizes
             if l.status == 'ACTIVE' and l.size and l.size.status == 'ACTIVE']
    return sorted(links, key=lambda l: (
        l.display_order if l.display_order is not None else 0, l.id))


def active_item_add_ons(item):
    """Active add-on links for an item, ordered for display."""
    links = [l for l in item.item_add_ons
             if l.status == 'ACTIVE' and l.add_on and l.add_on.status == 'ACTIVE']
    return sorted(links, key=lambda l: (
        l.display_order if l.display_order is not None else 0, l.id))


def add_on_limits(item):
    """Selection limits for an item's add-ons.

    max_addons is None when the restaurant allows an UNLIMITED number of
    add-ons - the item-level NULL is the explicit "no cap" design.
    """
    return {
        'min_addons': int(item.min_addons or 0),
        'max_addons': int(item.max_addons) if item.max_addons is not None else None,
        'allow_customer_note': bool(item.allow_customer_note),
    }
