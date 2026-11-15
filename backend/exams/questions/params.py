from rest_framework.exceptions import ValidationError


def choice(request, name, allowed, default):
    value = request.query_params.get(name, default)
    if value not in allowed:
        raise ValidationError({name: f"Choose one of {list(allowed)}."})
    return value
