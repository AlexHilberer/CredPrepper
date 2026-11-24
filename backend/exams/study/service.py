from exams.accounts.preferences import preferences_of


def is_tracking(user, mode):
    """Whether the person keeps the results of a study mode (`practice`, `exam` or `cards`)."""
    return preferences_of(user)[f"track_{mode}"]
