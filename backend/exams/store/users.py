from exams.store.clients import table
from exams.store.concurrency import modify_record
from exams.store.records import User
from exams.store.tables import delete_row, get_record, list_records, save_record

USERS, USER_PARTITION = "users", "u"


def list_users():
    return sorted(list_records(USERS, USER_PARTITION, User), key=lambda user: user.username.lower())


def get_user(user_id):
    return get_record(USERS, USER_PARTITION, user_id, User)


def shown_names(users):
    return {user.username: user.shown_name for user in users}


def find_user(username):
    return next((user for user in list_users() if user.username.lower() == username.lower()), None)


def update_user(user_id, change, create=None):
    """Change a stored user in place (`change(user)`), safe against concurrent saves; `create()` makes
    the user if missing.
    """
    return modify_record(table(USERS), USER_PARTITION, user_id, User, change, create)


def save_user(user):
    save_record(USERS, USER_PARTITION, user.id, user)


def delete_user(user_id):
    delete_row(USERS, USER_PARTITION, user_id)
