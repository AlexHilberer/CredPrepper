import logging
from datetime import timedelta

from rest_framework.exceptions import Throttled

from config.system_config import setting
from exams.core.clock import utc_now
from exams.store import quotas
logger = logging.getLogger(__name__)
KEEP_DAYS = 2

LIMITS = {
    "helper_turns": setting("quotas", "helper_turns"),
    "voice_turns": setting("quotas", "voice_turns"),
    "submissions": setting("quotas", "submissions"),
    "uploads": setting("quotas", "uploads"),
    "import_starts": setting("quotas", "import_starts"),
    "export_builds": setting("quotas", "export_builds"),
}
THINGS = {
    "helper_turns": "assistant messages",
    "voice_turns": "voice turns",
    "submissions": "question submissions",
    "uploads": "picture uploads",
    "import_starts": "import starts",
    "export_builds": "PDF builds",
}


def consume(user, kind):
    """Counts one use of `kind` against the person's daily limit; admins are exempt, an overrun is a 429."""
    if user.is_admin:
        return
    limit = LIMITS[kind]
    now = utc_now()
    count = quotas.increment(user.id, now.strftime("%Y-%m-%d"), kind, limit)
    if count is None:
        raise Throttled(detail=f"Daily limit for {THINGS[kind]} reached ({limit}). It resets at midnight UTC.")
    if count == 1:
        try:
            quotas.prune(user.id, (now - timedelta(days=KEEP_DAYS)).strftime("%Y-%m-%d"))
        except Exception:
            logger.warning("Could not delete old quota rows of %s", user.id, exc_info=True)
