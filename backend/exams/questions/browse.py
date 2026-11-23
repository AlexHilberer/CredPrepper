from concurrent.futures import ThreadPoolExecutor

from rest_framework.exceptions import PermissionDenied, ValidationError

from exams.ai import embeddings
from exams.questions import verification
from exams.questions.lookups import fetch_rows, group_by_exam
from exams.questions.problems import matches_filter, problems_of
from exams.questions.question_views import area_filter, text_filter, type_filter
from exams.store import checks, questions
from exams.store.records import STATUS_UNVERIFIED

PRESETS = ("unverified", "problems", "retired", "unchecked", "findings", "all")
MAX_SELECTED = 300
SEARCH_THREADS = 8


def stored_checks(exams):
    """{exam slug: {number: check}} for the checkable exams."""
    slugs = [slug for slug, exam in exams.items() if verification.checkable(exam)]
    with ThreadPoolExecutor(SEARCH_THREADS) as pool:
        listed = pool.map(checks.list_checks, slugs)
        return {slug: {c.number: c for c in found} for slug, found in zip(slugs, listed)}


def scoped_exams(request, exams):
    """The exams to list: the one named by `?exam=` (it must be maintained) or all of them."""
    slug = request.query_params.get("exam", "")
    if not slug:
        return exams
    if slug not in exams:
        raise PermissionDenied("Only maintainers of this exam can browse its questions.")
    return {slug: exams[slug]}


def request_filters(request):
    """The `area`, `type` and `verdict` params as the filters `narrowed` takes."""
    verdicts = request.query_params.getlist("verdict")
    unknown = [verdict for verdict in verdicts if verdict not in verification.VERDICTS]
    if unknown:
        raise ValidationError({"verdict": f"Unknown verdict {unknown}; expected any of {list(verification.VERDICTS)}."})
    areas, types = request.query_params.getlist("area"), request.query_params.getlist("type")
    return {
        "area": area_filter(areas) if areas else None,
        "kind": type_filter(types) if types else None,
        "verdict": verdicts,
    }


def verdict_of(row, stored):
    check = stored.get(row["exam"], {}).get(row["number"])
    return check.verdict if check else ""


def in_preset(preset, row, stored, problem="", state="open", loose=False):
    """Whether a light row belongs to the preset; `unchecked` is only the missing or failed checks (stale ones
    need the document), or with `loose` every live row of a checkable exam.
    """
    if preset == "retired":
        return bool(row["retired"])
    if row["retired"]:
        return False
    if preset == "unverified":
        return row["status"] == STATUS_UNVERIFIED
    if preset == "problems":
        return any(matches_filter(item, problem, state) for item in problems_of(row))
    if preset == "all":
        return True
    verdict = verdict_of(row, stored)
    if row["exam"] not in stored:
        return False
    if preset == "unchecked":
        return loose or verdict in ("", "failed")
    return verdict in verification.CHANGING


def narrow_scan(preset):
    """The light rows a preset can contain, with the narrowest table query."""
    if preset == "unverified":
        return questions.scan(status=STATUS_UNVERIFIED)
    if preset == "problems":
        return questions.scan(area_unset_or_type="answer_reveal")
    if preset == "retired":
        return questions.scan(retired="only")
    return questions.scan()


def narrowed(rows, area=None, kind=None, verdict=None, stored=None):
    """Rows kept by the area and type filters (functions) and the current check verdicts (a list)."""
    for keep in (area, kind):
        if keep:
            rows = [row for row in rows if keep(row)]
    if verdict:
        rows = [row for row in rows if verdict_of(row, stored or {}) in verdict]
    return rows


def lean_rows(exams):
    """Rows of the given exams (retired ones too) with only the columns the presets and filters read."""
    slug = next(iter(exams)) if len(exams) == 1 else None
    return [row for row in questions.scan(slug, retired="show", columns=questions.LEAN_COLUMNS) if row["exam"] in exams]


def rows_for(preset, exams, stored=None, problem="", state="open", loose=False, **filters):
    """Light rows of the preset in the given exams (slug -> exam) with the cheap filters applied."""
    stored = stored if stored is not None else {}
    rows = [row for row in narrow_scan(preset) if row["exam"] in exams]
    rows = [row for row in rows if in_preset(preset, row, stored, problem, state, loose)]
    return narrowed(rows, stored=stored, **filters)


def preset_counts(rows, stored):
    """The size of every preset in one pass over the light rows (a stale check counts as checked)."""
    counts = dict.fromkeys(PRESETS, 0)
    for row in rows:
        if row["retired"]:
            counts["retired"] += 1
            continue
        counts["all"] += 1
        counts["unverified"] += row["status"] == STATUS_UNVERIFIED
        counts["problems"] += any(not item["accepted"] for item in problems_of(row))
        if row["exam"] in stored:
            verdict = verdict_of(row, stored)
            counts["unchecked"] += verdict in ("", "failed")
            counts["findings"] += verdict in verification.CHANGING
    return counts


def sorted_rows(rows, preset, exams):
    """Unverified rows oldest first, the others by exam code and number."""
    if preset == "unverified":
        return sorted(rows, key=lambda row: (row["created_at"], row["exam"], row["number"]))
    return sorted(rows, key=lambda row: (exams[row["exam"]].code, row["number"]))


def with_stale(rows, stored):
    """The `unchecked` rows plus those whose check no longer matches the question (reads their documents)."""
    missing = [row for row in rows if verdict_of(row, stored) in ("", "failed")]
    checked = [row for row in rows if verdict_of(row, stored) not in ("", "failed")]

    def stale(item):
        slug, group = item
        return [
            row
            for row, question in fetch_rows(slug, group)
            if stored[slug][row["number"]].text_hash != embeddings.digest_of(question)
        ]

    with ThreadPoolExecutor(SEARCH_THREADS) as pool:
        stale_rows = [row for found in pool.map(stale, group_by_exam(checked).items()) for row in found]
    return missing + stale_rows


def search(request, rows):
    """Keeps the rows that match `?q=`, reading the documents of each exam on its own thread."""
    if not request.query_params.get("q", "").strip():
        return rows
    by_exam = group_by_exam(rows)
    with ThreadPoolExecutor(SEARCH_THREADS) as pool:
        kept = pool.map(lambda slug: text_filter(request, slug, by_exam[slug]), by_exam)
    return [row for found in kept for row in found]
