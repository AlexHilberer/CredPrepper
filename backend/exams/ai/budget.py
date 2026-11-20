"""The monthly spending limit (cost control) of the model resource: how to recognise it and when it resets."""

import calendar
import urllib.error
from datetime import datetime, timezone

from config.system_config import setting
from exams.core.errors import BudgetBlocked

HEADER = "x-ms-budget-cause"
CAUSE = "budget_exceeded"
MARKER = "Budget exceeded for cost control"
CHECK_NOTE = "The monthly model budget (cost control) is used up; check again after the next reset."


class BudgetExhausted(BudgetBlocked):
    """The model resource refused a call because its monthly cost control is used up."""

    def __init__(self, message=None):
        super().__init__(message or message_for(datetime.now(timezone.utc)))


def is_budget_block(error, body=""):
    """True for the 429 the cost control answers with, found by its header or by its message."""
    if not isinstance(error, urllib.error.HTTPError) or error.code != 429:
        return False
    return error.headers.get(HEADER, "") == CAUSE or MARKER in body


def reset_on(year, month):
    day = min(setting("budget", "reset_day"), calendar.monthrange(year, month)[1])
    return datetime(year, month, day, tzinfo=timezone.utc)


def last_reset(now):
    this_month = reset_on(now.year, now.month)
    if this_month <= now:
        return this_month
    return reset_on(now.year - 1, 12) if now.month == 1 else reset_on(now.year, now.month - 1)


def next_reset(now):
    this_month = reset_on(now.year, now.month)
    if this_month > now:
        return this_month
    return reset_on(now.year + 1, 1) if now.month == 12 else reset_on(now.year, now.month + 1)


def message_for(now):
    return (
        "The monthly model budget (cost control) is used up. "
        f"It continues automatically on {next_reset(now).strftime('%d %b %Y').lstrip('0')}."
    )
