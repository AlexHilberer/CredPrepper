from rest_framework.exceptions import ValidationError

MAX_DIGITS = 18


def body(request):
    """The JSON object a client sent."""
    if not isinstance(request.data, dict):
        raise ValidationError({"non_field_errors": "Send a JSON object."})
    return request.data


def parse_int(value):
    """A non-negative int for ASCII digit text, else None (`str.isdigit` also accepts characters like '²')."""
    if isinstance(value, str) and value.isascii() and value.isdigit() and len(value) <= MAX_DIGITS:
        return int(value)
    return None
