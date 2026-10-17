from app import create_app, db
from app.models import AuditLog
import json
app = create_app()
with app.app_context():
    db.session.add(AuditLog(user_id=999, restaurant_id=999, action='RESERVE', entity_type='resource', entity_id=1, metadata_json=None))
    db.session.commit()
    print('before:', db.session.query(AuditLog).filter(AuditLog.user_id == 999).count())
    AuditLog.query.filter(AuditLog.user_id.in_([999])).delete(synchronize_session=False)
    db.session.commit()
    print('after user_id.in_ delete:', db.session.query(AuditLog).filter(AuditLog.user_id == 999).count())
    print('remaining 23/24/999 rows:', db.session.query(AuditLog).filter(AuditLog.user_id.in_([23,24,999])).count())
