from flask import session


class CurrentUser:
    def __init__(self, user_type, user_id, username=None, restaurant_id=None, branch_id=None, role=None):
        self.user_type = user_type
        self.user_id = user_id
        self.username = username
        self.restaurant_id = restaurant_id
        self.branch_id = branch_id
        self.role = role


def set_auth_session(user_type, user_id, username=None, restaurant_id=None, branch_id=None, role=None):
    session.clear()
    session['user_type'] = user_type
    session['user_id'] = user_id
    session['username'] = username
    if restaurant_id is not None:
        session['restaurant_id'] = restaurant_id
    if branch_id is not None:
        session['branch_id'] = branch_id
    if role is not None:
        session['role'] = role


def get_current_user():
    user_type = session.get('user_type')
    if not user_type:
        return None
    return CurrentUser(
        user_type=user_type,
        user_id=session.get('user_id'),
        username=session.get('username'),
        restaurant_id=session.get('restaurant_id'),
        branch_id=session.get('branch_id'),
        role=session.get('role'),
    )


def clear_auth_session():
    session.clear()