"""Reads system.toml once; the environment variable CERTPREPPER_<SECTION>_<KEY> overrides a value."""

import os
import tomllib
from functools import lru_cache
from pathlib import Path

PATH = Path(__file__).with_name("system.toml")


@lru_cache(maxsize=1)
def load():
    with PATH.open("rb") as handle:
        return tomllib.load(handle)


def setting(section, key):
    """The value of `key` in `[section]`, with the type of the file's value (a bad override raises a
    ValueError naming the variable).
    """
    try:
        value = load()[section][key]
    except KeyError as error:
        raise KeyError(f"system.toml has no [{section}] {key}") from error
    name = f"CERTPREPPER_{section}_{key}".upper()
    override = os.environ.get(name)
    if override is None:
        return value
    try:
        return type(value)(override)
    except ValueError as error:
        raise ValueError(f"{name}={override!r} is not a valid {type(value).__name__}") from error
