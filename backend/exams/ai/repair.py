"""The text that sends a model its own answer back to be fixed."""

import json


def previous(answer):
    return f"Your previous answer:\n{json.dumps(answer, ensure_ascii=False)}\n"


def repair_request(answer, problems):
    return (
        f"{previous(answer)}It fails these checks: {json.dumps(problems)}\n"
        "Fix exactly these problems and keep everything else."
    )
