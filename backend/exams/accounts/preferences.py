import re

from rest_framework.exceptions import ValidationError

# Allowed values per preference; the first entry of each is the default.
CHOICES = {
    "page_size": [25, 1, 5, 10, 50],
    "verified_only": [True, False],
    "reveal_solutions": [False, True],
    "track_progress": [True, False],
}
# Preferences that are a list of exam slugs, with the most they may hold.
SLUG_LISTS = {"pinned_exams": 50}
SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{0,99}$")
DEFAULT_PREFERENCES = {**{key: values[0] for key, values in CHOICES.items()}, **{key: [] for key in SLUG_LISTS}}


def preferences_of(user):
    stored = {key: value for key, value in user.preferences.items() if key in CHOICES}
    lists = {key: list(user.preferences.get(key) or []) for key in SLUG_LISTS}
    return {**{key: values[0] for key, values in CHOICES.items()}, **stored, **lists}


def validate_slug_list(key, value):
    if (
        not isinstance(value, list)
        or len(value) > SLUG_LISTS[key]
        or len(set(value)) != len(value)
        or not all(isinstance(item, str) and SLUG.match(item) for item in value)
    ):
        return f"Send a list of at most {SLUG_LISTS[key]} different exam slugs."
    return None


def validate_preferences(changes):
    if not isinstance(changes, dict):
        raise ValidationError({"non_field_errors": "Send a JSON object."})
    errors = {}
    for key, value in changes.items():
        if key in SLUG_LISTS:
            message = validate_slug_list(key, value)
            if message:
                errors[key] = message
        elif key not in CHOICES:
            errors[key] = "Unknown preference."
        elif type(value) is not type(CHOICES[key][0]) or value not in CHOICES[key]:
            errors[key] = f"Choose one of {CHOICES[key]}."
    if errors:
        raise ValidationError(errors)
    return changes
