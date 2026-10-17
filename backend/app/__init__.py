from flask import Flask, redirect, send_from_directory, abort, request, after_this_request
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_cors import CORS
from flask_wtf.csrf import CSRFProtect
from dotenv import load_dotenv
import os

load_dotenv()

db = SQLAlchemy()
migrate = Migrate()
csrf = CSRFProtect()


def create_app(config_name=None):
    app = Flask(__name__)
    app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-secret-change-in-production')
    app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get(
        'DATABASE_URL',
        'postgresql://postgres:CHANGE-ME@localhost:5432/restaurant_menu_db'
    )
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    app.config['SESSION_COOKIE_HTTPONLY'] = True
    app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
    app.config['REMEMBER_COOKIE_HTTPONLY'] = True
    app.config['WTF_CSRF_ENABLED'] = False  # API-driven; CSRF handled via session cookie

    # Google Sign-In configuration (OAuth 2.0 / OpenID Connect)
    # These are read from environment variables (.env file via python-dotenv)
    app.config['GOOGLE_CLIENT_ID'] = os.environ.get('GOOGLE_CLIENT_ID', '')
    app.config['GOOGLE_CLIENT_SECRET'] = os.environ.get('GOOGLE_CLIENT_SECRET', '')

    db.init_app(app)
    migrate.init_app(app, db)
    csrf.init_app(app)
    CORS(app, supports_credentials=True, origins=['*'])

    from app.models import (
        Admin, User, Restaurant, Branch, RestaurantInfo, RestaurantCategory,
        RestaurantItem, BranchCategoryAvailability, BranchItemAvailability,
        RestaurantVat, Customer, CustomerOrder, CustomerOrderItem,
        RestaurantTable, OrderStatusHistory, AuditLog, UserBranch,
        RestaurantSize, ItemSize, RestaurantAddOn, ItemAddOn,
        CustomerOrderItemAddOn
    )

    from app.routes import (
        auth_routes,
        restaurant_routes,
        admin_routes,
        branch_routes,
        category_routes,
        item_routes,
        info_routes,
        user_routes,
        vat_routes,
        order_routes,
        customer_routes,
        menu_routes,
        about_routes,
        table_routes
    )
    from app.routes.option_routes import sizes_bp, addons_bp

    app.register_blueprint(auth_routes.bp)
    app.register_blueprint(restaurant_routes.bp)
    app.register_blueprint(admin_routes.bp)
    app.register_blueprint(branch_routes.bp)
    app.register_blueprint(category_routes.bp)
    app.register_blueprint(item_routes.bp)
    app.register_blueprint(info_routes.bp)
    app.register_blueprint(user_routes.bp)
    app.register_blueprint(vat_routes.bp)
    app.register_blueprint(order_routes.bp)
    app.register_blueprint(customer_routes.bp)
    app.register_blueprint(menu_routes.bp)
    app.register_blueprint(about_routes.bp)
    app.register_blueprint(table_routes.bp)
    # Phase 8: reusable size / add-on libraries (see app/routes/option_routes.py)
    app.register_blueprint(sizes_bp)
    app.register_blueprint(addons_bp)

    @app.route('/api/health')
    def health():
        """
        Lightweight health check: verifies both Flask availability and the
        PostgreSQL connection. Never exposes credentials or connection strings.
        """
        db_ok = False
        try:
            db.session.execute(db.text('SELECT 1'))
            db.session.rollback()
            db_ok = True
        except Exception:
            db_ok = False

        result = {'status': 'ok', 'database': 'connected' if db_ok else 'unavailable'}
        code = 200 if db_ok else 503
        return result, code

    @app.after_request
    def set_cache_headers(response):
        """
        Prevent browsers from using stale cached frontend JavaScript.
        Stale cached api.js/auth.js (e.g. with an old hardcoded API base)
        silently breaks the session-cookie flow and causes login loops.
        """
        if request.path.startswith('/api'):
            response.headers['Cache-Control'] = 'no-store'
        else:
            response.headers['Cache-Control'] = 'no-cache, must-revalidate'
        return response

    # ------------------------------------------------------------------
    # Serve the React production build from Flask itself (same origin).
    # This guarantees the session cookie is always sent with API requests
    # and eliminates all cross-origin/CORS authentication issues.
    #
    # Flask exposes ONLY the compiled frontend-react/dist build plus the
    # /uploads directory — the legacy static frontend directories are no
    # longer served.
    # ------------------------------------------------------------------
    # backend/app/__init__.py → backend/app → backend → <project root>
    project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    react_dist = os.path.join(project_root, 'frontend-react', 'dist')

    @app.route('/')
    def index():
        return redirect('/login')

    # Backward-compatible deep links from the pre-React era now point
    # straight at their React routes (never at legacy HTML files).
    _LEGACY_PAGE_REDIRECTS = {
        '/login/login.html': '/login',
        '/login/register.html': '/register',
        '/admin/admin_dashboard/admin.html': '/admin',
        '/dashboard/dashboard.html': '/restaurant',
        '/branch-dashboard/branch-dashboard.html': '/branch',
        '/restaurant-select/restaurant-select.html': '/customer',
    }
    for _rule, _target in _LEGACY_PAGE_REDIRECTS.items():
        app.add_url_rule(
            _rule,
            endpoint='legacy_redirect_' + _rule.strip('/').replace('/', '_').replace('.', '_'),
            view_func=lambda _target=_target: redirect(_target),
            methods=['GET'],
        )

    @app.route('/uploads/<path:filename>')
    def serve_uploads(filename):
        """Serve uploaded menu images (filesystem-backed storage with DB reference)."""
        upload_root = os.path.join(project_root, 'uploads')
        parts = filename.replace('\\', '/').split('/')
        if any(part.startswith('.') for part in parts):
            abort(404)
        full_path = os.path.join(upload_root, filename)
        if not os.path.isfile(full_path):
            abort(404)
        return send_from_directory(upload_root, filename)

    @app.route('/<path:filename>')
    def serve_react(filename):
        """
        Serve the compiled React build. Known files (hashed JS/CSS bundles,
        public images) are served as-is; every other path returns the SPA
        shell so the React router can handle — or 404 — the route itself.
        """
        parts = filename.replace('\\', '/').split('/')
        if any(part.startswith('.') for part in parts):
            abort(404)
        full_path = os.path.join(react_dist, filename)
        if filename and os.path.isfile(full_path):
            return send_from_directory(react_dist, filename)
        if os.path.isfile(os.path.join(react_dist, 'index.html')):
            return send_from_directory(react_dist, 'index.html')
        abort(404)

    return app
