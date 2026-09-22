from rest_framework.exceptions import ValidationError

# Allowed values per preference; the first entry of each is the default.
CHOICES = {
    "page_size": [25, 1, 5, 10, 50],
    "verified_only": [True, False],
    "reveal_solutions": [False, True],
    "solutions": [False, True],
    "explanations": [True, False],
    "order": ["area", "random"],
    "case_studies": ["appendix", "inline"],
    "scenarios": ["inline", "appendix"],
}
DEFAULT_PREFERENCES = {key: values[0] for key, values in CHOICES.items()}


def preferences_of(profile):
    return {**DEFAULT_PREFERENCES, **{key: value for key, value in profile.preferences.items() if key in CHOICES}}


def validate_preferences(changes):
    """Return the valid changes or raise with one message per bad key."""
    if not isinstance(changes, dict):
        raise ValidationError({"non_field_errors": "Send a JSON object."})
    errors = {}
    for key, value in changes.items():
        if key not in CHOICES:
            errors[key] = "Unknown preference."
        elif type(value) is not type(CHOICES[key][0]) or value not in CHOICES[key]:
            errors[key] = f"Choose one of {CHOICES[key]}."
    if errors:
        raise ValidationError(errors)
    return changes
