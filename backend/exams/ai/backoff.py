"""Random extra wait for retries, so parallel callers that were throttled together do not retry together."""

import random


def with_jitter(wait, cap):
    return min(wait + random.uniform(0, wait / 2), cap)
