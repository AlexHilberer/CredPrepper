"""The shape of one turn of a conversation as the pages send it."""


def is_chat_turn(item):
    return isinstance(item, dict) and item.get("role") in ("user", "assistant") and isinstance(item.get("content"), str)
