from rest_framework.exceptions import ValidationError

MAX_DIGITS = 18


def body(request):
    if not isinstance(request.data, dict):
        raise ValidationError({"non_field_errors": "Send a JSON object."})
    return request.data


def is_whole(value):
    """True for a JSON integer (`bool` is an `int` subclass and does not count)."""
    return type(value) is int


def parse_int(value):
    """A non-negative int for ASCII digit text, else None (`str.isdigit` also accepts characters like '²')."""
    if isinstance(value, str) and value.isascii() and value.isdigit() and len(value) <= MAX_DIGITS:
        return int(value)
    return None
