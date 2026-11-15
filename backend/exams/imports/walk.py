"""Applies a change to every text inside nested lists and dicts."""


def walk_strings(value, change):
    """A copy of `value` with `change(text)` applied to each string in it."""
    if isinstance(value, str):
        return change(value)
    if isinstance(value, list):
        return [walk_strings(item, change) for item in value]
    if isinstance(value, dict):
        return {key: walk_strings(item, change) for key, item in value.items()}
    return value
