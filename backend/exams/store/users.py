"""The users store: the SQL or the Table implementation, chosen by STORE_BACKEND."""

from django.conf import settings

if settings.STORE_BACKEND == "sql":
    from exams.store.sql.users import *  # noqa: F403
else:
    from exams.store.table.users import *  # noqa: F403
