from datetime import datetime, timedelta

from exams.core.clock import utc_now
from exams.store import users as user_store

SEEN_INTERVAL = timedelta(minutes=15)


def mark_seen(user):
    """Record activity; throttled so a busy session does not write on every request."""
    now = utc_now()
    if user.last_seen_at and now - datetime.fromisoformat(user.last_seen_at) < SEEN_INTERVAL:
        return False
    user.last_seen_at = now.isoformat()
    return True


def record_activity(user):
    """Store only the activity time, so a role changed meanwhile is kept."""
    last_seen_at = user.last_seen_at
    user_store.update_user(user.id, lambda stored: setattr(stored, "last_seen_at", last_seen_at))
