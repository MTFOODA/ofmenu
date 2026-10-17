from functools import wraps
from flask import jsonify
from app.auth import get_current_user


def login_required(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        user = get_current_user()
        if not user:
            return jsonify({'error': 'Authentication required'}), 401
        return func(*args, **kwargs)
    return wrapper


def admin_required(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        user = get_current_user()
        if not user:
            return jsonify({'error': 'Authentication required'}), 401
        if user.user_type != 'admin':
            return jsonify({'error': 'Administrator access required'}), 403
        return func(*args, **kwargs)
    return wrapper


def customer_required(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        user = get_current_user()
        if not user:
            return jsonify({'error': 'Authentication required'}), 401
        if user.user_type != 'customer':
            return jsonify({'error': 'Customer access required'}), 403
        return func(*args, **kwargs)
    return wrapper


def restaurant_user_required(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        user = get_current_user()
        if not user:
            return jsonify({'error': 'Authentication required'}), 401
        if user.user_type != 'restaurant_user':
            return jsonify({'error': 'Restaurant staff access required'}), 403
        return func(*args, **kwargs)
    return wrapper


def primary_user_required(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        user = get_current_user()
        if not user:
            return jsonify({'error': 'Authentication required'}), 401
        if user.user_type != 'restaurant_user' or user.role != 'PRIMARY_USER':
            return jsonify({'error': 'Primary restaurant user access required'}), 403
        return func(*args, **kwargs)
    return wrapper


def branch_user_required(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        user = get_current_user()
        if not user:
            return jsonify({'error': 'Authentication required'}), 401
        if user.user_type != 'restaurant_user' or user.role != 'BRANCH_USER':
            return jsonify({'error': 'Branch user access required'}), 403
        return func(*args, **kwargs)
    return wrapper


def any_restaurant_user_required(func):
    """
    Allows PRIMARY_USER or BRANCH_USER.
    Restricted to that user's own restaurant.
    """
    @wraps(func)
    def wrapper(*args, **kwargs):
        user = get_current_user()
        if not user:
            return jsonify({'error': 'Authentication required'}), 401
        if user.user_type != 'restaurant_user':
            return jsonify({'error': 'Restaurant staff access required'}), 403
        return func(*args, **kwargs)
    return wrapper