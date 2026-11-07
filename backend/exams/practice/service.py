from exams.accounts.preferences import preferences_of


def is_tracking(user):
    return preferences_of(user)["track_progress"]
