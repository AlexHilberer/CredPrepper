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
