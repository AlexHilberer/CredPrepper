from concurrent.futures import ThreadPoolExecutor

from exams.ai import embeddings
from exams.questions import verification
from exams.questions.problems import matches_filter, problems_of
from exams.questions.question_views import text_filter
from exams.store import checks, questions
from exams.store.records import STATUS_UNVERIFIED

PRESETS = ("unverified", "problems", "retired", "unchecked", "findings", "all")
MAX_SELECTED = 300
SEARCH_THREADS = 8


def stored_checks(exams):
    """{exam slug: {number: check}} for the checkable exams."""
    return {
        slug: {c.number: c for c in checks.list_checks(slug)}
        for slug, exam in exams.items()
        if verification.checkable(exam)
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


def rows_for(preset, exams, stored=None, problem="", state="open", loose=False, **filters):
    """Light rows of the preset in the given exams (slug -> exam) with the cheap filters applied."""
    stored = stored if stored is not None else {}
    rows = [row for row in narrow_scan(preset) if row["exam"] in exams]
    rows = [row for row in rows if in_preset(preset, row, stored, problem, state, loose)]
    return narrowed(rows, stored=stored, **filters)


def with_stale(rows, stored):
    """The `unchecked` rows plus those whose check no longer matches the question (reads their documents)."""
    missing = [row for row in rows if verdict_of(row, stored) in ("", "failed")]
    checked = [row for row in rows if verdict_of(row, stored) not in ("", "failed")]
    by_exam = {}
    for row in checked:
        by_exam.setdefault(row["exam"], []).append(row)

    def stale(item):
        slug, group = item
        found = []
        for start in range(0, len(group), questions.FETCH_SIZE):
            chunk = group[start : start + questions.FETCH_SIZE]
            full = questions.fetch((slug, row["number"]) for row in chunk)
            found += [
                row
                for row in chunk
                if (question := full.get((slug, row["number"])))
                and stored[slug][row["number"]].text_hash != embeddings.digest_of(question)
            ]
        return found

    with ThreadPoolExecutor(SEARCH_THREADS) as pool:
        stale_rows = [row for found in pool.map(stale, by_exam.items()) for row in found]
    return missing + stale_rows


def search(request, rows):
    """Keeps the rows that match `?q=`, reading the documents of each exam on its own thread."""
    if not request.query_params.get("q", "").strip():
        return rows
    by_exam = {}
    for row in rows:
        by_exam.setdefault(row["exam"], []).append(row)
    with ThreadPoolExecutor(SEARCH_THREADS) as pool:
        kept = pool.map(lambda slug: text_filter(request, slug, by_exam[slug]), by_exam)
    return [row for found in kept for row in found]
