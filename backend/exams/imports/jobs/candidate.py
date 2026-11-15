from rest_framework.exceptions import ValidationError

from exams.questions.question_validation import validate_submission


class Candidate:
    """One question of an uploaded document: the submission to validate and what to report about it."""

    def __init__(self, index, data, panel_key, area_name, retired, source_url, issues=(), source_number=0):
        self.index, self.data, self.panel_key, self.area_name = index, data, panel_key, area_name
        self.retired, self.source_url, self.issues, self.source_number = (
            retired,
            source_url,
            list(issues),
            source_number,
        )
        self.errors, self.cleaned = {}, None
        self.check = ""  # set when the completeness check finds information missing
        self.pages = []  # the pages of the source PDF the question was read from


class AreasOnly:
    """validate_submission only reads `exam.areas`; this lets a not-yet-created exam be validated."""

    def __init__(self, areas):
        self.areas = areas


def find_area(areas, name):
    return next((area for area in areas if area["name"].casefold() == name.casefold()), None)


def read_areas(document):
    """The area names a document lists."""
    return [name for name in document.get("areas") or [] if isinstance(name, str) and name.strip()]


def read_panels(entries, **sources):
    """{id: panel} of the case studies or scenarios a document defines; `sources` maps each panel field to its key in the file."""
    return {
        entry["id"]: {field: entry.get(source) for field, source in sources.items()}
        for entry in entries or []
        if isinstance(entry, dict) and isinstance(entry.get("id"), str)
    }


def validated(data, areas):
    """(cleaned submission or None, {path: message} the editor's rules found)."""
    try:
        return validate_submission(AreasOnly(areas), [], data), {}
    except ValidationError as error:
        return None, error.detail if isinstance(error.detail, dict) else {}
