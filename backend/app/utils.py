import json
from app import db
from app.models import AuditLog


def log_audit(user_id=None, restaurant_id=None, action='', entity_type=None, entity_id=None, metadata_json=None):
    try:
        entry = AuditLog(
            user_id=user_id,
            restaurant_id=restaurant_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            metadata_json=json.dumps(metadata_json) if isinstance(metadata_json, dict) else metadata_json
        )
        db.session.add(entry)
        db.session.commit()
    except Exception:
        # Audit logging must never break the main operation.
        db.session.rollback()


def get_branch_ids_for_user(user):
    """
    Returns list of branch ids the given restaurant user can access.
    For PRIMARY_USER: all branches of their restaurant.
    For BRANCH_USER: branches in user_branches table.
    """
    from app.models import UserBranch, Branch

    if user.role == 'PRIMARY_USER':
        branches = Branch.query.filter_by(restaurant_id=user.restaurant_id).all()
        return [b.id for b in branches]

    links = UserBranch.query.filter_by(user_id=user.user_id).all()
    return [link.branch_id for link in links]