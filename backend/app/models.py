from datetime import datetime, timezone
from werkzeug.security import generate_password_hash, check_password_hash
from app import db


def utcnow():
    return datetime.now(timezone.utc)


class Admin(db.Model):
    __tablename__ = 'admin'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    status = db.Column(db.String(20), nullable=False, default='ACTIVE')
    preferred_language = db.Column(db.String(5), nullable=True)  # 'en' | 'ar'
    preferred_theme = db.Column(db.String(10), nullable=True)    # 'light' | 'dark'
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
    created_by = db.Column(db.String(120), nullable=False, default='system')
    updated_by = db.Column(db.String(120), nullable=False, default='system')

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Restaurant(db.Model):
    __tablename__ = 'restaurants'
    id = db.Column(db.Integer, primary_key=True)
    # Bilingual business name (Phase 7). restaurant_name is the legacy column,
    # kept in sync with restaurant_name_en for backward compatibility.
    restaurant_name = db.Column(db.String(200), nullable=False)
    restaurant_name_ar = db.Column(db.String(200), nullable=False)
    restaurant_name_en = db.Column(db.String(200), nullable=False)
    status = db.Column(db.String(20), nullable=False, default='ACTIVE')
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
    created_by = db.Column(db.String(120), nullable=False, default='system')
    updated_by = db.Column(db.String(120), nullable=False, default='system')

    users = db.relationship('User', backref='restaurant', lazy=True)
    branches = db.relationship('Branch', backref='restaurant', lazy=True)
    categories = db.relationship('RestaurantCategory', backref='restaurant', lazy=True)
    items = db.relationship('RestaurantItem', backref='restaurant', lazy=True)
    info = db.relationship('RestaurantInfo', backref='restaurant', uselist=False, lazy=True)
    vats = db.relationship('RestaurantVat', backref='restaurant', lazy=True)
    tables = db.relationship('RestaurantTable', backref='restaurant', lazy=True)


class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False)  # PRIMARY_USER / BRANCH_USER
    restaurant_id = db.Column(db.Integer, db.ForeignKey('restaurants.id'), nullable=False)
    status = db.Column(db.String(20), nullable=False, default='ACTIVE')
    preferred_language = db.Column(db.String(5), nullable=True)  # 'en' | 'ar'
    preferred_theme = db.Column(db.String(10), nullable=True)    # 'light' | 'dark'
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
    created_by = db.Column(db.String(120), nullable=False, default='system')
    updated_by = db.Column(db.String(120), nullable=False, default='system')

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class UserBranch(db.Model):
    __tablename__ = 'user_branches'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    restaurant_id = db.Column(db.Integer, db.ForeignKey('restaurants.id'), nullable=False)
    branch_id = db.Column(db.Integer, db.ForeignKey('branches.id'), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
    created_by = db.Column(db.String(120), nullable=False, default='system')
    updated_by = db.Column(db.String(120), nullable=False, default='system')

    __table_args__ = (
        db.UniqueConstraint('user_id', 'branch_id', name='uq_user_branch'),
    )


class Branch(db.Model):
    __tablename__ = 'branches'
    id = db.Column(db.Integer, primary_key=True)
    restaurant_id = db.Column(db.Integer, db.ForeignKey('restaurants.id'), nullable=False)
    # Bilingual branch name (Phase 7); branch_name kept synced with _en.
    branch_name = db.Column(db.String(200), nullable=False)
    branch_name_ar = db.Column(db.String(200), nullable=False)
    branch_name_en = db.Column(db.String(200), nullable=False)
    branch_code = db.Column(db.String(50), nullable=True)
    address = db.Column(db.String(300), nullable=True)
    total_resources = db.Column(db.Integer, nullable=False, default=0)
    status = db.Column(db.String(20), nullable=False, default='ACTIVE')
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
    created_by = db.Column(db.String(120), nullable=False, default='system')
    updated_by = db.Column(db.String(120), nullable=False, default='system')

    tables = db.relationship('RestaurantTable', backref='branch', lazy=True)
    info = db.relationship('RestaurantInfo', backref='branch', lazy=True)


class RestaurantInfo(db.Model):
    __tablename__ = 'restaurant_info'
    id = db.Column(db.Integer, primary_key=True)
    restaurant_id = db.Column(db.Integer, db.ForeignKey('restaurants.id'), nullable=False)
    branch_id = db.Column(db.Integer, db.ForeignKey('branches.id'), nullable=True)
    address = db.Column(db.String(300), nullable=True)
    phone = db.Column(db.String(50), nullable=True)
    whatsapp = db.Column(db.String(50), nullable=True)
    # Bilingual customer-facing "About" description (Phase 7); description is
    # the legacy column kept in sync with _en for backward compatibility.
    description = db.Column(db.Text, nullable=True)
    description_ar = db.Column(db.Text, nullable=True)
    description_en = db.Column(db.Text, nullable=True)
    google_maps = db.Column(db.String(500), nullable=True)
    opening_hours = db.Column(db.String(200), nullable=True)
    number_of_tables = db.Column(db.Integer, nullable=True, default=0)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
    created_by = db.Column(db.String(120), nullable=False, default='system')
    updated_by = db.Column(db.String(120), nullable=False, default='system')


class RestaurantCategory(db.Model):
    __tablename__ = 'restaurant_categories'
    id = db.Column(db.Integer, primary_key=True)
    restaurant_id = db.Column(db.Integer, db.ForeignKey('restaurants.id'), nullable=False)
    # Bilingual category name (Phase 7); category_name kept synced with _en.
    # The _ar / _en columns are declared as VARCHAR(200) to match what
    # migration b2c3d4e5f6a7 actually created in PostgreSQL (it used 200 for
    # every business-name pair). Declaring 120 here produced permanent
    # model-vs-database drift in `flask db check`; the live column is left
    # untouched — this only makes the model tell the truth.
    category_name = db.Column(db.String(120), nullable=False)
    category_name_ar = db.Column(db.String(200), nullable=False)
    category_name_en = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    display_order = db.Column(db.Integer, nullable=True, default=0)
    status = db.Column(db.String(20), nullable=False, default='ACTIVE')
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
    created_by = db.Column(db.String(120), nullable=False, default='system')
    updated_by = db.Column(db.String(120), nullable=False, default='system')

    items = db.relationship('RestaurantItem', backref='category', lazy=True)


class RestaurantItem(db.Model):
    __tablename__ = 'restaurant_items'
    id = db.Column(db.Integer, primary_key=True)
    restaurant_id = db.Column(db.Integer, db.ForeignKey('restaurants.id'), nullable=False)
    category_id = db.Column(db.Integer, db.ForeignKey('restaurant_categories.id'), nullable=False)
    # Bilingual item name/description (Phase 7); item_name/description are the
    # legacy columns kept in sync (name -> _en, description -> _en).
    item_name = db.Column(db.String(200), nullable=False)
    item_name_ar = db.Column(db.String(200), nullable=False)
    item_name_en = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    description_ar = db.Column(db.Text, nullable=True)
    description_en = db.Column(db.Text, nullable=True)
    price = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    image = db.Column(db.String(500), nullable=True)
    status = db.Column(db.String(20), nullable=False, default='ACTIVE')
    display_order = db.Column(db.Integer, nullable=True, default=0)
    # --- Customer-facing configuration (Phase 8) -------------------------------
    # `status` is the soft-delete flag (ACTIVE / INACTIVE) and is NOT reused for
    # customer visibility: an INACTIVE item disappears from the restaurant's own
    # item list, while an invisible item must stay fully manageable by
    # restaurant/admin users. Hence a dedicated column.
    # server_default=True guarantees every EXISTING row stays visible after the
    # migration, so no current menu item is accidentally hidden.
    is_visible_to_customer = db.Column(
        db.Boolean, nullable=False, default=True, server_default=db.true()
    )
    # Whether the customer may attach a free-text note to this item.
    allow_customer_note = db.Column(
        db.Boolean, nullable=False, default=False, server_default=db.false()
    )
    # Add-on selection limits. max_addons = NULL means UNLIMITED (a deliberate
    # design instead of an arbitrary large sentinel number).
    min_addons = db.Column(db.Integer, nullable=False, default=0, server_default='0')
    max_addons = db.Column(db.Integer, nullable=True, default=None)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
    created_by = db.Column(db.String(120), nullable=False, default='system')
    updated_by = db.Column(db.String(120), nullable=False, default='system')

    item_sizes = db.relationship('ItemSize', backref='item', lazy=True,
                                 cascade='all, delete-orphan')
    item_add_ons = db.relationship('ItemAddOn', backref='item', lazy=True,
                                   cascade='all, delete-orphan')


class RestaurantSize(db.Model):
    """Reusable bilingual size belonging to ONE restaurant (e.g. Small/Medium/Large).

    The size itself carries NO price: the price is item-specific and lives on
    ItemSize, so the same "Large" can cost 160 EGP on a burger and 95 EGP on a
    pizza.
    """
    __tablename__ = 'restaurant_sizes'

    id = db.Column(db.Integer, primary_key=True)
    restaurant_id = db.Column(db.Integer, db.ForeignKey('restaurants.id'), nullable=False)
    name_ar = db.Column(db.String(120), nullable=False)
    name_en = db.Column(db.String(120), nullable=False)
    display_order = db.Column(db.Integer, nullable=True, default=0)
    status = db.Column(db.String(20), nullable=False, default='ACTIVE')
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
    created_by = db.Column(db.String(120), nullable=False, default='system')
    updated_by = db.Column(db.String(120), nullable=False, default='system')

    __table_args__ = (
        db.UniqueConstraint('restaurant_id', 'name_ar', 'name_en', name='uq_restaurant_size_name'),
        db.Index('ix_restaurant_sizes_restaurant', 'restaurant_id', 'status'),
    )


class BranchCategoryAvailability(db.Model):
    __tablename__ = 'branch_category_availability'
    id = db.Column(db.Integer, primary_key=True)
    branch_id = db.Column(db.Integer, db.ForeignKey('branches.id'), nullable=False)
    category_id = db.Column(db.Integer, db.ForeignKey('restaurant_categories.id'), nullable=False)
    is_available = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
    created_by = db.Column(db.String(120), nullable=False, default='system')
    updated_by = db.Column(db.String(120), nullable=False, default='system')

    __table_args__ = (
        db.UniqueConstraint('branch_id', 'category_id', name='uq_branch_category'),
    )


class ItemSize(db.Model):
    """Item <-> Size link carrying the ITEM-SPECIFIC price for that size."""
    __tablename__ = 'item_sizes'

    id = db.Column(db.Integer, primary_key=True)
    item_id = db.Column(db.Integer, db.ForeignKey('restaurant_items.id'), nullable=False)
    size_id = db.Column(db.Integer, db.ForeignKey('restaurant_sizes.id'), nullable=False)
    # NULL price = fall back to the parent item's base price at read time.
    price = db.Column(db.Numeric(10, 2), nullable=True)
    display_order = db.Column(db.Integer, nullable=True, default=0)
    status = db.Column(db.String(20), nullable=False, default='ACTIVE')
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
    created_by = db.Column(db.String(120), nullable=False, default='system')
    updated_by = db.Column(db.String(120), nullable=False, default='system')

    size = db.relationship('RestaurantSize', backref='item_sizes', lazy=True)

    __table_args__ = (
        db.UniqueConstraint('item_id', 'size_id', name='uq_item_size'),
        db.Index('ix_item_sizes_item', 'item_id', 'status'),
    )


class RestaurantAddOn(db.Model):
    """Reusable bilingual add-on belonging to ONE restaurant (ketchup, extra
    cheese, ...). Deliberately GENERIC - there is no dedicated "sauce" table.
    One add-on row can be attached to many items through ItemAddOn.
    """
    __tablename__ = 'restaurant_add_ons'

    id = db.Column(db.Integer, primary_key=True)
    restaurant_id = db.Column(db.Integer, db.ForeignKey('restaurants.id'), nullable=False)
    name_ar = db.Column(db.String(120), nullable=False)
    name_en = db.Column(db.String(120), nullable=False)
    description_ar = db.Column(db.Text, nullable=True)
    description_en = db.Column(db.Text, nullable=True)
    # Surcharge added on top of the item/size price when selected.
    price = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    display_order = db.Column(db.Integer, nullable=True, default=0)
    status = db.Column(db.String(20), nullable=False, default='ACTIVE')
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
    created_by = db.Column(db.String(120), nullable=False, default='system')
    updated_by = db.Column(db.String(120), nullable=False, default='system')

    __table_args__ = (
        db.UniqueConstraint('restaurant_id', 'name_ar', 'name_en', name='uq_restaurant_add_on_name'),
        db.Index('ix_restaurant_add_ons_restaurant', 'restaurant_id', 'status'),
    )


class ItemAddOn(db.Model):
    """Item <-> Add-on link (no price: the price is add-on-global)."""
    __tablename__ = 'item_add_ons'

    id = db.Column(db.Integer, primary_key=True)
    item_id = db.Column(db.Integer, db.ForeignKey('restaurant_items.id'), nullable=False)
    add_on_id = db.Column(db.Integer, db.ForeignKey('restaurant_add_ons.id'), nullable=False)
    display_order = db.Column(db.Integer, nullable=True, default=0)
    status = db.Column(db.String(20), nullable=False, default='ACTIVE')
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
    created_by = db.Column(db.String(120), nullable=False, default='system')
    updated_by = db.Column(db.String(120), nullable=False, default='system')

    add_on = db.relationship('RestaurantAddOn', backref='item_add_ons', lazy=True)

    __table_args__ = (
        db.UniqueConstraint('item_id', 'add_on_id', name='uq_item_add_on'),
        db.Index('ix_item_add_ons_item', 'item_id', 'status'),
    )


class BranchItemAvailability(db.Model):
    __tablename__ = 'branch_item_availability'
    id = db.Column(db.Integer, primary_key=True)
    branch_id = db.Column(db.Integer, db.ForeignKey('branches.id'), nullable=False)
    item_id = db.Column(db.Integer, db.ForeignKey('restaurant_items.id'), nullable=False)
    is_available = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
    created_by = db.Column(db.String(120), nullable=False, default='system')
    updated_by = db.Column(db.String(120), nullable=False, default='system')

    __table_args__ = (
        db.UniqueConstraint('branch_id', 'item_id', name='uq_branch_item'),
    )


class RestaurantVat(db.Model):
    __tablename__ = 'restaurant_vats'
    id = db.Column(db.Integer, primary_key=True)
    restaurant_id = db.Column(db.Integer, db.ForeignKey('restaurants.id'), nullable=False)
    vat_percentage = db.Column(db.Numeric(5, 2), nullable=False, default=0)
    status = db.Column(db.String(20), nullable=False, default='ACTIVE')
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
    created_by = db.Column(db.String(120), nullable=False, default='system')
    updated_by = db.Column(db.String(120), nullable=False, default='system')


class Customer(db.Model):
    __tablename__ = 'customers'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    username = db.Column(db.String(120), unique=True, nullable=True, index=True)
    email = db.Column(db.String(200), unique=True, nullable=False, index=True)
    phone = db.Column(db.String(50), nullable=True)
    password_hash = db.Column(db.String(255), nullable=False)
    google_id = db.Column(db.String(255), unique=True, nullable=True, index=True)
    status = db.Column(db.String(20), nullable=False, default='ACTIVE')
    preferred_language = db.Column(db.String(5), nullable=True)  # 'en' | 'ar'
    preferred_theme = db.Column(db.String(10), nullable=True)    # 'light' | 'dark'
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class CustomerOrder(db.Model):
    __tablename__ = 'customer_orders'
    id = db.Column(db.Integer, primary_key=True)
    customer_id = db.Column(db.Integer, db.ForeignKey('customers.id'), nullable=False)
    restaurant_id = db.Column(db.Integer, db.ForeignKey('restaurants.id'), nullable=False)
    branch_id = db.Column(db.Integer, db.ForeignKey('branches.id'), nullable=False)
    table_number = db.Column(db.String(20), nullable=False)
    # Structured resource reference (kept in sync with table_number for backward compatibility).
    resource_id = db.Column(db.Integer, db.ForeignKey('restaurant_tables.id'), nullable=True)
    resource_type = db.Column(db.String(20), nullable=True)
    resource_number = db.Column(db.Integer, nullable=True)
    subtotal_before_vat = db.Column(db.Numeric(12, 2), nullable=False)
    vat_percentage = db.Column(db.Numeric(5, 2), nullable=False, default=0)
    vat_amount = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    total_after_vat = db.Column(db.Numeric(12, 2), nullable=False)
    status = db.Column(db.String(20), nullable=False, default='PENDING')
    order_number = db.Column(db.String(30), nullable=False)
    requested_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    accepted_at = db.Column(db.DateTime(timezone=True), nullable=True)
    ready_at = db.Column(db.DateTime(timezone=True), nullable=True)
    completed_at = db.Column(db.DateTime(timezone=True), nullable=True)
    preparation_minutes = db.Column(db.Integer, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
    created_by = db.Column(db.String(120), nullable=False, default='system')
    updated_by = db.Column(db.String(120), nullable=False, default='system')

    items = db.relationship('CustomerOrderItem', backref='order', lazy=True)
    history = db.relationship('OrderStatusHistory', backref='order', lazy=True)

    __table_args__ = (
        db.Index('ix_customer_orders_status', 'status'),
        db.Index('ix_customer_orders_branch_status', 'branch_id', 'status'),
        db.Index('ix_customer_orders_resource', 'resource_id'),
    )


class CustomerOrderItem(db.Model):
    __tablename__ = 'customer_order_items'
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('customer_orders.id'), nullable=False)
    item_id = db.Column(db.Integer, db.ForeignKey('restaurant_items.id'), nullable=False)
    item_name_snapshot = db.Column(db.String(200), nullable=False)
    item_price_snapshot = db.Column(db.Numeric(10, 2), nullable=False)
    quantity = db.Column(db.Integer, nullable=False, default=1)
    subtotal = db.Column(db.Numeric(12, 2), nullable=False)
    # --- Option snapshots (Phase 8) --------------------------------------------
    # Everything below is a SNAPSHOT taken at order time. Historical orders are
    # never re-priced from the live item/size/add-on tables, so later changes to
    # a price, a disable, or a removal can never corrupt a past order.
    size_id = db.Column(db.Integer, db.ForeignKey('restaurant_sizes.id'), nullable=True)
    size_name_snapshot = db.Column(db.String(120), nullable=True)
    size_name_ar_snapshot = db.Column(db.String(120), nullable=True)
    size_name_en_snapshot = db.Column(db.String(120), nullable=True)
    size_price_snapshot = db.Column(db.Numeric(10, 2), nullable=True)
    # Per-order-item customer request (e.g. "no onions please"). NOT a global
    # item description.
    customer_note = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    add_ons = db.relationship('CustomerOrderItemAddOn', backref='order_item', lazy=True,
                              cascade='all, delete-orphan')

    __table_args__ = (
        db.Index('ix_order_items_order_id', 'order_id'),
        db.Index('ix_order_items_item_id', 'item_id'),
    )


class CustomerOrderItemAddOn(db.Model):
    """Snapshot of ONE add-on selected on ONE order item, with the price that
    was actually charged. Lets the restaurant dashboard render historical
    orders correctly even after the add-on is renamed, repriced or disabled.
    """
    __tablename__ = 'customer_order_item_add_ons'

    id = db.Column(db.Integer, primary_key=True)
    order_item_id = db.Column(db.Integer, db.ForeignKey('customer_order_items.id'), nullable=False)
    add_on_id = db.Column(db.Integer, db.ForeignKey('restaurant_add_ons.id'), nullable=True)
    name_snapshot = db.Column(db.String(120), nullable=False)
    name_ar_snapshot = db.Column(db.String(120), nullable=True)
    name_en_snapshot = db.Column(db.String(120), nullable=True)
    price_snapshot = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    __table_args__ = (
        db.Index('ix_order_item_add_ons_order_item', 'order_item_id'),
    )


class RestaurantTable(db.Model):
    __tablename__ = 'restaurant_tables'
    id = db.Column(db.Integer, primary_key=True)
    restaurant_id = db.Column(db.Integer, db.ForeignKey('restaurants.id'), nullable=False)
    branch_id = db.Column(db.Integer, db.ForeignKey('branches.id'), nullable=False)
    # Backward-compatible display name, e.g. "Table 1" / "Chair 3" ("5", "10" from legacy data).
    table_number = db.Column(db.String(20), nullable=False)
    # Structured resource classification.
    resource_type = db.Column(db.String(20), nullable=True)  # TABLE / CHAIR
    resource_number = db.Column(db.Integer, nullable=True)   # 1-based number within type+branch
    status = db.Column(db.String(20), nullable=False, default='ACTIVE')
    # Occupancy state: AVAILABLE (free) / OCCUPIED (reserved by a customer or tied to an active order).
    occupancy = db.Column(db.String(20), nullable=False, default='AVAILABLE')
    reserved_by_customer_id = db.Column(db.Integer, db.ForeignKey('customers.id'), nullable=True)
    reserved_at = db.Column(db.DateTime(timezone=True), nullable=True)
    active_order_id = db.Column(db.Integer, db.ForeignKey('customer_orders.id'), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
    created_by = db.Column(db.String(120), nullable=False, default='system')
    updated_by = db.Column(db.String(120), nullable=False, default='system')

    __table_args__ = (
        db.UniqueConstraint('branch_id', 'table_number', name='uq_branch_table'),
        # Unique only among active resources so historical rows stay reproducible.
        db.Index('uq_branch_resource', 'branch_id', 'resource_type', 'resource_number',
                 unique=True, postgresql_where=db.text("status = 'ACTIVE'")),
        db.Index('ix_tables_branch_occupancy', 'branch_id', 'occupancy'),
        db.Index('ix_tables_active_order', 'active_order_id'),
    )


class OrderStatusHistory(db.Model):
    __tablename__ = 'order_status_history'
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('customer_orders.id'), nullable=False)
    old_status = db.Column(db.String(20), nullable=True)
    new_status = db.Column(db.String(20), nullable=False)
    changed_by = db.Column(db.String(120), nullable=True)
    changed_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)


class AuditLog(db.Model):
    __tablename__ = 'audit_logs'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, nullable=True)
    restaurant_id = db.Column(db.Integer, nullable=True)
    action = db.Column(db.String(120), nullable=False)
    entity_type = db.Column(db.String(80), nullable=True)
    entity_id = db.Column(db.Integer, nullable=True)
    metadata_json = db.Column(db.Text, nullable=True)
    timestamp = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)


class CustomerSession(db.Model):
    """
    A customer's active restaurant visit.

    Persists the full journey context (restaurant -> branch -> resource) so it
    survives page navigation, browser refreshes, and even logout/login. The
    session stays ACTIVE until the branch user completes the customer's order,
    at which point the resource is released and the session is COMPLETED.
    Logout must NOT end this session while an order/resource is still active.

    Statuses (adapted to the existing order lifecycle):
      ACTIVE        - resource reserved, customer still choosing (no order yet)
      ORDER_PLACED  - an active order is bound to this session
      COMPLETED     - order completed/paid, resource released
      CANCELLED     - customer released their reservation before ordering
    """
    __tablename__ = 'customer_sessions'

    id = db.Column(db.Integer, primary_key=True)
    customer_id = db.Column(db.Integer, db.ForeignKey('customers.id'), nullable=False, index=True)
    restaurant_id = db.Column(db.Integer, db.ForeignKey('restaurants.id'), nullable=False)
    branch_id = db.Column(db.Integer, db.ForeignKey('branches.id'), nullable=False)
    resource_id = db.Column(db.Integer, db.ForeignKey('restaurant_tables.id'), nullable=False)
    resource_type = db.Column(db.String(20), nullable=True)
    resource_number = db.Column(db.Integer, nullable=True)
    active_order_id = db.Column(db.Integer, db.ForeignKey('customer_orders.id'), nullable=True)
    status = db.Column(db.String(20), nullable=False, default='ACTIVE', index=True)
    started_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    completed_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_by = db.Column(db.String(120), nullable=True)
    updated_by = db.Column(db.String(120), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    resource = db.relationship('RestaurantTable', backref='customer_sessions', lazy=True)

    __table_args__ = (
        db.Index('ix_customer_sessions_open',
                 'customer_id', 'status',
                 postgresql_where=db.text("status IN ('ACTIVE', 'ORDER_PLACED')")),
    )


class CategoryHistory(db.Model):
    __tablename__ = 'restaurant_categories_history'
    id = db.Column(db.Integer, primary_key=True)
    category_id = db.Column(db.Integer, nullable=False, index=True)  # original id
    restaurant_id = db.Column(db.Integer, nullable=False, index=True)
    category_name = db.Column(db.String(120), nullable=False)
    # 200 to match the live columns created by migration b2c3d4e5f6a7
    # (see RestaurantCategory for the same rationale).
    category_name_ar = db.Column(db.String(200), nullable=True)
    category_name_en = db.Column(db.String(200), nullable=True)
    description = db.Column(db.Text, nullable=True)
    display_order = db.Column(db.Integer, nullable=True, default=0)
    status = db.Column(db.String(20), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=True)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_by = db.Column(db.String(120), nullable=True)
    updated_by = db.Column(db.String(120), nullable=True)
    deleted_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    deleted_by = db.Column(db.String(120), nullable=True)


class ItemHistory(db.Model):
    __tablename__ = 'restaurant_items_history'
    id = db.Column(db.Integer, primary_key=True)
    item_id = db.Column(db.Integer, nullable=False, index=True)  # original id
    restaurant_id = db.Column(db.Integer, nullable=False, index=True)
    category_id = db.Column(db.Integer, nullable=True)
    item_name = db.Column(db.String(200), nullable=False)
    item_name_ar = db.Column(db.String(200), nullable=True)
    item_name_en = db.Column(db.String(200), nullable=True)
    description = db.Column(db.Text, nullable=True)
    description_ar = db.Column(db.Text, nullable=True)
    description_en = db.Column(db.Text, nullable=True)
    price = db.Column(db.Numeric(10, 2), nullable=True, default=0)
    image = db.Column(db.String(500), nullable=True)
    # Phase 8 customer-facing configuration, archived alongside the item.
    is_visible_to_customer = db.Column(db.Boolean, nullable=True)
    allow_customer_note = db.Column(db.Boolean, nullable=True)
    min_addons = db.Column(db.Integer, nullable=True)
    max_addons = db.Column(db.Integer, nullable=True)
    status = db.Column(db.String(20), nullable=True)
    display_order = db.Column(db.Integer, nullable=True, default=0)
    created_at = db.Column(db.DateTime(timezone=True), nullable=True)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_by = db.Column(db.String(120), nullable=True)
    updated_by = db.Column(db.String(120), nullable=True)
    deleted_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    deleted_by = db.Column(db.String(120), nullable=True)


class BranchCategoryAvailabilityHistory(db.Model):
    __tablename__ = 'branch_category_availability_history'
    id = db.Column(db.Integer, primary_key=True)
    restaurant_id = db.Column(db.Integer, nullable=False, index=True)
    branch_id = db.Column(db.Integer, nullable=False, index=True)
    category_id = db.Column(db.Integer, nullable=False)
    is_available = db.Column(db.Boolean, nullable=True, default=True)
    deleted_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    deleted_by = db.Column(db.String(120), nullable=True)


class BranchItemAvailabilityHistory(db.Model):
    __tablename__ = 'branch_item_availability_history'
    id = db.Column(db.Integer, primary_key=True)
    restaurant_id = db.Column(db.Integer, nullable=False, index=True)
    branch_id = db.Column(db.Integer, nullable=False, index=True)
    item_id = db.Column(db.Integer, nullable=False)
    is_available = db.Column(db.Boolean, nullable=True, default=True)
    deleted_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    deleted_by = db.Column(db.String(120), nullable=True)

class VatHistory(db.Model):
    __tablename__ = 'restaurant_vats_history'
    id = db.Column(db.Integer, primary_key=True)
    vat_id = db.Column(db.Integer, nullable=False, index=True)  # original id
    restaurant_id = db.Column(db.Integer, nullable=False, index=True)
    vat_percentage = db.Column(db.Numeric(5, 2), nullable=True, default=0)
    status = db.Column(db.String(20), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=True)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_by = db.Column(db.String(120), nullable=True)
    updated_by = db.Column(db.String(120), nullable=True)
    deleted_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    deleted_by = db.Column(db.String(120), nullable=True)


class InfoHistory(db.Model):
    __tablename__ = 'restaurant_info_history'
    id = db.Column(db.Integer, primary_key=True)
    info_id = db.Column(db.Integer, nullable=False, index=True)  # original id
    restaurant_id = db.Column(db.Integer, nullable=False, index=True)
    branch_id = db.Column(db.Integer, nullable=True)
    address = db.Column(db.String(300), nullable=True)
    phone = db.Column(db.String(50), nullable=True)
    whatsapp = db.Column(db.String(50), nullable=True)
    description = db.Column(db.Text, nullable=True)
    description_ar = db.Column(db.Text, nullable=True)
    description_en = db.Column(db.Text, nullable=True)
    google_maps = db.Column(db.String(500), nullable=True)
    opening_hours = db.Column(db.String(200), nullable=True)
    number_of_tables = db.Column(db.Integer, nullable=True, default=0)
    created_at = db.Column(db.DateTime(timezone=True), nullable=True)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_by = db.Column(db.String(120), nullable=True)
    updated_by = db.Column(db.String(120), nullable=True)
    deleted_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    deleted_by = db.Column(db.String(120), nullable=True)


# ---------------------------------------------------------------------------
# HISTORY / ARCHIVE TABLES
# ---------------------------------------------------------------------------
# When an admin deletes a restaurant, ALL of its related rows are copied into
# these *_history tables (inside one transaction) before being removed from
# the active tables. The original primary keys are preserved as *_id columns
# so an archived restaurant can later be rendered exactly as it was.
# deleted_at / deleted_by record when and who archived the data.

class RestaurantHistory(db.Model):
    __tablename__ = 'restaurants_history'
    id = db.Column(db.Integer, primary_key=True)
    restaurant_id = db.Column(db.Integer, nullable=False, index=True)  # original restaurants.id
    restaurant_name = db.Column(db.String(200), nullable=False)
    restaurant_name_ar = db.Column(db.String(200), nullable=True)
    restaurant_name_en = db.Column(db.String(200), nullable=True)
    status = db.Column(db.String(20), nullable=False, default='ACTIVE')
    created_at = db.Column(db.DateTime(timezone=True), nullable=True)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_by = db.Column(db.String(120), nullable=True)
    updated_by = db.Column(db.String(120), nullable=True)
    deleted_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    deleted_by = db.Column(db.String(120), nullable=True)


class UserHistory(db.Model):
    __tablename__ = 'users_history'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, nullable=False, index=True)  # original users.id
    username = db.Column(db.String(120), nullable=False)
    password_hash = db.Column(db.String(255), nullable=True)
    role = db.Column(db.String(20), nullable=False)
    restaurant_id = db.Column(db.Integer, nullable=False, index=True)
    status = db.Column(db.String(20), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=True)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_by = db.Column(db.String(120), nullable=True)
    updated_by = db.Column(db.String(120), nullable=True)
    deleted_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    deleted_by = db.Column(db.String(120), nullable=True)


class UserBranchHistory(db.Model):
    __tablename__ = 'user_branches_history'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, nullable=False, index=True)
    restaurant_id = db.Column(db.Integer, nullable=False, index=True)
    branch_id = db.Column(db.Integer, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=True)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_by = db.Column(db.String(120), nullable=True)
    updated_by = db.Column(db.String(120), nullable=True)
    deleted_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    deleted_by = db.Column(db.String(120), nullable=True)


class BranchHistory(db.Model):
    __tablename__ = 'branches_history'
    id = db.Column(db.Integer, primary_key=True)
    branch_id = db.Column(db.Integer, nullable=False, index=True)  # original branches.id
    restaurant_id = db.Column(db.Integer, nullable=False, index=True)
    branch_name = db.Column(db.String(200), nullable=False)
    branch_name_ar = db.Column(db.String(200), nullable=True)
    branch_name_en = db.Column(db.String(200), nullable=True)
    branch_code = db.Column(db.String(50), nullable=True)
    address = db.Column(db.String(300), nullable=True)
    total_resources = db.Column(db.Integer, nullable=True, default=0)
    status = db.Column(db.String(20), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=True)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_by = db.Column(db.String(120), nullable=True)
    updated_by = db.Column(db.String(120), nullable=True)
    deleted_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    deleted_by = db.Column(db.String(120), nullable=True)
class TableHistory(db.Model):
    __tablename__ = 'restaurant_tables_history'
    id = db.Column(db.Integer, primary_key=True)
    table_id = db.Column(db.Integer, nullable=False, index=True)  # original restaurant_tables.id
    restaurant_id = db.Column(db.Integer, nullable=False, index=True)
    branch_id = db.Column(db.Integer, nullable=True, index=True)
    table_number = db.Column(db.String(20), nullable=True)
    resource_type = db.Column(db.String(20), nullable=True)
    resource_number = db.Column(db.Integer, nullable=True)
    status = db.Column(db.String(20), nullable=True)
    occupancy = db.Column(db.String(20), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=True)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_by = db.Column(db.String(120), nullable=True)
    updated_by = db.Column(db.String(120), nullable=True)
    deleted_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    deleted_by = db.Column(db.String(120), nullable=True)


class OrderHistory(db.Model):
    __tablename__ = 'customer_orders_history'
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, nullable=False, index=True)  # original customer_orders.id
    customer_id = db.Column(db.Integer, nullable=True)
    restaurant_id = db.Column(db.Integer, nullable=False, index=True)
    branch_id = db.Column(db.Integer, nullable=True, index=True)
    table_number = db.Column(db.String(20), nullable=True)
    resource_id = db.Column(db.Integer, nullable=True)
    resource_type = db.Column(db.String(20), nullable=True)
    resource_number = db.Column(db.Integer, nullable=True)
    subtotal_before_vat = db.Column(db.Numeric(12, 2), nullable=True)
    vat_percentage = db.Column(db.Numeric(5, 2), nullable=True)
    vat_amount = db.Column(db.Numeric(12, 2), nullable=True)
    total_after_vat = db.Column(db.Numeric(12, 2), nullable=True)
    status = db.Column(db.String(20), nullable=True)
    order_number = db.Column(db.String(30), nullable=True)
    requested_at = db.Column(db.DateTime(timezone=True), nullable=True)
    accepted_at = db.Column(db.DateTime(timezone=True), nullable=True)
    ready_at = db.Column(db.DateTime(timezone=True), nullable=True)
    completed_at = db.Column(db.DateTime(timezone=True), nullable=True)
    preparation_minutes = db.Column(db.Integer, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=True)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=True)
    deleted_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    deleted_by = db.Column(db.String(120), nullable=True)


class OrderItemHistory(db.Model):
    __tablename__ = 'customer_order_items_history'
    id = db.Column(db.Integer, primary_key=True)
    order_item_id = db.Column(db.Integer, nullable=False, index=True)  # original id
    order_id = db.Column(db.Integer, nullable=False, index=True)       # original order id
    item_id = db.Column(db.Integer, nullable=True)
    item_name_snapshot = db.Column(db.String(200), nullable=True)
    item_price_snapshot = db.Column(db.Numeric(10, 2), nullable=True)
    quantity = db.Column(db.Integer, nullable=True)
    subtotal = db.Column(db.Numeric(12, 2), nullable=True)
    # Phase 8 option snapshots, archived so historical orders stay readable.
    size_name_snapshot = db.Column(db.String(120), nullable=True)
    size_name_ar_snapshot = db.Column(db.String(120), nullable=True)
    size_name_en_snapshot = db.Column(db.String(120), nullable=True)
    size_price_snapshot = db.Column(db.Numeric(10, 2), nullable=True)
    customer_note = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=True)
    deleted_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    deleted_by = db.Column(db.String(120), nullable=True)


class OrderItemAddOnHistory(db.Model):
    """Archive of the add-ons selected on an order item, with the price charged."""
    __tablename__ = 'customer_order_item_add_ons_history'
    id = db.Column(db.Integer, primary_key=True)
    order_item_add_on_id = db.Column(db.Integer, nullable=False, index=True)  # original id
    order_item_id = db.Column(db.Integer, nullable=False, index=True)
    add_on_id = db.Column(db.Integer, nullable=True, index=True)
    name_snapshot = db.Column(db.String(120), nullable=True)
    name_ar_snapshot = db.Column(db.String(120), nullable=True)
    name_en_snapshot = db.Column(db.String(120), nullable=True)
    price_snapshot = db.Column(db.Numeric(10, 2), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=True)
    deleted_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    deleted_by = db.Column(db.String(120), nullable=True)


class RestaurantSizeHistory(db.Model):
    __tablename__ = 'restaurant_sizes_history'
    id = db.Column(db.Integer, primary_key=True)
    size_id = db.Column(db.Integer, nullable=False, index=True)  # original id
    restaurant_id = db.Column(db.Integer, nullable=False, index=True)
    name_ar = db.Column(db.String(120), nullable=True)
    name_en = db.Column(db.String(120), nullable=True)
    display_order = db.Column(db.Integer, nullable=True)
    status = db.Column(db.String(20), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=True)
    deleted_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    deleted_by = db.Column(db.String(120), nullable=True)


class ItemSizeHistory(db.Model):
    __tablename__ = 'item_sizes_history'
    id = db.Column(db.Integer, primary_key=True)
    item_size_id = db.Column(db.Integer, nullable=False, index=True)  # original id
    item_id = db.Column(db.Integer, nullable=False, index=True)
    size_id = db.Column(db.Integer, nullable=False, index=True)
    price = db.Column(db.Numeric(10, 2), nullable=True)
    display_order = db.Column(db.Integer, nullable=True)
    status = db.Column(db.String(20), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=True)
    deleted_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    deleted_by = db.Column(db.String(120), nullable=True)


class RestaurantAddOnHistory(db.Model):
    __tablename__ = 'restaurant_add_ons_history'
    id = db.Column(db.Integer, primary_key=True)
    add_on_id = db.Column(db.Integer, nullable=False, index=True)  # original id
    restaurant_id = db.Column(db.Integer, nullable=False, index=True)
    name_ar = db.Column(db.String(120), nullable=True)
    name_en = db.Column(db.String(120), nullable=True)
    description_ar = db.Column(db.Text, nullable=True)
    description_en = db.Column(db.Text, nullable=True)
    price = db.Column(db.Numeric(10, 2), nullable=True)
    display_order = db.Column(db.Integer, nullable=True)
    status = db.Column(db.String(20), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=True)
    deleted_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    deleted_by = db.Column(db.String(120), nullable=True)


class ItemAddOnHistory(db.Model):
    __tablename__ = 'item_add_ons_history'
    id = db.Column(db.Integer, primary_key=True)
    item_add_on_id = db.Column(db.Integer, nullable=False, index=True)  # original id
    item_id = db.Column(db.Integer, nullable=False, index=True)
    add_on_id = db.Column(db.Integer, nullable=False, index=True)
    display_order = db.Column(db.Integer, nullable=True)
    status = db.Column(db.String(20), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=True)
    deleted_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    deleted_by = db.Column(db.String(120), nullable=True)
