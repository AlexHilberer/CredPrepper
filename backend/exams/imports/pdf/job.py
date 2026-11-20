"""Processes an uploaded PDF dump: pages → windows read by the model → stitched questions → import-format candidates."""

import logging
import os
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor

from config.system_config import setting
from exams.ai import embeddings, llm
from exams.ai.budget import BudgetExhausted
from exams.ai.foundry import EmbeddingUnavailable, is_enabled
from exams.ai.similarity_text import similarity_text, stem_text
from exams.core.boilerplate import strip_boilerplate
from exams.imports.jobs.processing import download, fail, stage_candidates
from exams.imports.pdf import answers as pdf_answers
from exams.imports.pdf import archive as pdf_archive
from exams.imports.pdf import areas as pdf_areas
from exams.imports.pdf import build as pdf_build
from exams.imports.pdf import extract as pdf_extract
from exams.imports.pdf import prepare as pdf_prepare
from exams.imports.pdf import stitch as pdf_stitch
from exams.questions.schema import to_internal
from exams.store import catalog, files, imports

logger = logging.getLogger(__name__)

WORKERS = setting("pdf", "workers")
MAX_TOPICS = setting("pdf", "topic_limit")
GENERAL = "General"


def set_stage(job_id, text, done=0, total=0):
    imports.set_progress(job_id, text, done, total)


def count_tokens(job_id, usage):
    def add(stored):
        stored.tokens_in += usage.prompt
        stored.tokens_out += usage.completion

    imports.update_job(job_id, add)


def prepare_page(job_id, pdf_path, directory, page):
    text = pdf_prepare.page_text(pdf_path, page)
    with open(pdf_prepare.render_page(pdf_path, page, directory), "rb") as handle:
        files.put("imports", pdf_extract.page_blob(job_id, page, "jpg"), handle.read(), "image/jpeg")
    if text.strip():
        files.put("imports", pdf_extract.page_blob(job_id, page, "txt"), text.encode(), "text/plain")


def run_parallel(job_id, label, work, tasks):
    """Results of `work(task)` in task order, run by a few threads, with the job's stage showing the
    progress; a failure is returned as the exception.
    """
    results, done = [None] * len(tasks), 0
    stopped = threading.Event()  # the budget is used up: the tasks still waiting are not started

    def guarded(position):
        try:
            if stopped.is_set():
                raise BudgetExhausted()
            return position, work(tasks[position])
        except BudgetExhausted:
            stopped.set()
            raise
        except Exception as error:
            logger.warning("%s failed for %r: %r", label, tasks[position], error)
            return position, error

    with ThreadPoolExecutor(WORKERS) as pool:
        for position, result in pool.map(guarded, range(len(tasks))):
            results[position] = result
            done += 1
            if done % 3 == 0 or done == len(tasks):
                set_stage(job_id, f"{label} {done} of {len(tasks)}", done, len(tasks))
    return results


def gather(job, label, work, tasks, on_error):
    """One value per task in task order: `work(task)` returns (value, Usage), a failure becomes
    `on_error(task, error)`; the tokens of the successes are counted once.
    """
    usage, values = llm.Usage(), []
    for task, result in zip(tasks, run_parallel(job.id, label, work, tasks)):
        if isinstance(result, Exception):
            values.append(on_error(task, result))
        else:
            values.append(result[0])
            usage.add(result[1])
    count_tokens(job.id, usage)
    return values


def area_input(raw):
    """The text an area is chosen by: the cleaned question text, else the whole question's text; never
    empty, which the embedding service rejects.
    """
    text = stem_text(raw["text"])
    if not text:
        try:
            converted = to_internal(raw)
            text = similarity_text(converted["type"], converted["stem"], converted["answer_text"], converted["payload"])
        except (KeyError, TypeError, AttributeError):
            text = ""
    return text[:500] or "question"


def by_embeddings(job, names, raws):
    """The closest area name for each question, or None when the embedding service is off or fails."""
    if not names or not is_enabled():
        return None
    try:
        vectors = embeddings.unit_vectors(names + [area_input(raw) for raw in raws])
    except BudgetExhausted:
        raise
    except EmbeddingUnavailable as error:
        logger.warning("Area matching of import %s failed: %r", job.id, error)
        return None
    return [
        max(zip(names, vectors), key=lambda pair: embeddings.dot(vector, pair[1]))[0]
        for vector in vectors[len(names) :]
    ]


def sort_into_given(job, names, raws, default=""):
    """Sets `area` from a list of area names (the exam's own, or the ones the uploader listed): the
    model decides, embeddings fill in what it skipped, `default` is the last resort.
    """
    try:
        chosen, usage = pdf_areas.classify(names, [area_input(raw) for raw in raws])
        count_tokens(job.id, usage)
    except llm.LlmError as error:
        logger.warning("Sorting import %s into areas failed: %r", job.id, error)
        chosen = [None] * len(raws)
    fallback = by_embeddings(job, names, raws) if None in chosen else None
    for position, (raw, area) in enumerate(zip(raws, chosen)):
        raw["area"] = area or (fallback[position] if fallback else default)
    return names


def assign_areas(job, raws):
    """Sets each question's `area`; returns the area names of a proposed exam ([] for an existing one)."""
    if job.exam:
        exam = catalog.get_exam(job.exam)
        names = [area["name"] for area in exam.areas] if exam else []
        if names:
            sort_into_given(job, names, raws)
        else:
            for raw in raws:
                raw["area"] = ""
        return []
    given = job.new_exam.get("areas_given") or []
    if given:
        return sort_into_given(job, given, raws, default=given[0])
    topics = list(dict.fromkeys(raw["area"] for raw in raws if raw["area"]))
    names = topics if 0 < len(topics) <= MAX_TOPICS else [GENERAL]
    for raw in raws:
        raw["area"] = raw["area"] if raw["area"] in names else names[0]
    return names


def panels_of(stitched_panels):
    return {
        panel["title"]: {
            "kind": "case_study" if panel["question_type"] == "case_study" else "scenario",
            "title": panel["title"],
            "markdown": strip_boilerplate(panel["stem"]),
        }
        for panel in stitched_panels
    }


def unreadable(question, error):
    return {
        "type": "reveal",
        "text": question["stem"],
        "answer": "",
        "notes": [f"This question could not be converted: {error}"],
        "area": question["topic"].strip(),
    }


def valid_pages(item, page_count):
    """The pages of a question that exist in the PDF (the model may name a page that is not there)."""
    return [page for page in sorted(pdf_stitch.pages_of(item)) if 1 <= page <= page_count]


def numberless(item):
    """A question the model read without its number: converted like the others (the reviewer sees there
    is no number).
    """
    return {
        **item,
        "panel": None,
        "issues": item["issues"]
        + ["The question number was not read; check that it is not a copy of another question."],
    }


def fragment(item):
    return {
        "type": "reveal",
        "text": item["stem"],
        "answer": "",
        "notes": ["Text without a question number that could not be joined to a question."],
        "area": "",
    }


def read_pages(job, pdf_path, pages):
    with tempfile.TemporaryDirectory() as directory:
        failures = run_parallel(
            job.id,
            "Preparing page",
            lambda page: prepare_page(job.id, pdf_path, directory, page),
            list(range(1, pages + 1)),
        )
    broken = [page for page, result in enumerate(failures, 1) if isinstance(result, Exception)]
    if len(broken) == pages:
        raise pdf_prepare.PdfError(f"No page could be read: {failures[0]}")
    return broken


def read_windows(job, windows):
    warnings = []

    def unreadable_window(window, error):
        warnings.append(f"Pages {window[0]} to {window[1]} could not be read: {error}")
        return []

    items = gather(
        job,
        "Reading pages, window",
        lambda window: pdf_extract.read_window(job.id, *window),
        windows,
        unreadable_window,
    )
    return items, warnings


def find_missing_answers(job, stitched, page_count):
    """Looks up the answer of every choice question that has none (it may be printed on a later page);
    returns warnings for lookups that failed.
    """
    missing = [
        question
        for question in stitched
        if pdf_answers.needs_answer(question) and pdf_answers.page_range(question, page_count, 0)
    ]
    if not missing:
        return []
    warnings = []

    def failed_lookup(question, error):
        warnings.append(f"The answer of question {question['number']} could not be looked up: {error}")

    results = gather(
        job,
        "Looking for missing answers",
        lambda question: pdf_answers.look_up(job.id, question, page_count),
        missing,
        failed_lookup,
    )
    for question, result in zip(missing, results):
        if result is not None:
            pdf_answers.apply_answer(question, result, page_count)
    return warnings


def build_questions(job, stitched):
    return gather(
        job, "Converting question", lambda question: pdf_build.build_question(job.id, question), stitched, unreadable
    )


def process_pdf(job):
    """Run the whole pipeline for a claimed PDF job; ends in review, or failed with the reason."""
    handle, pdf_path = tempfile.mkstemp(suffix=".pdf")
    os.close(handle)
    try:
        if not download(job.id, pdf_path):
            return fail(job.id, "The uploaded file is missing.")
        pdf_archive.keep_source(job, pdf_path)
        pages = pdf_prepare.page_count(pdf_path)
        warnings = [f"Page {page} could not be read." for page in read_pages(job, pdf_path, pages)]
        items, window_warnings = read_windows(job, pdf_prepare.plan_windows(pages))
        warnings += window_warnings
        set_stage(job.id, "Joining the questions")
        stitched, panels, loose = pdf_stitch.stitch(items)
        if not stitched:
            return fail(job.id, "No questions were found in the PDF." + (f" {warnings[0]}" if warnings else ""))
        warnings += find_missing_answers(job, stitched, pages)
        questions = stitched + [numberless(item) for item in loose if pdf_stitch.looks_like_question(item)]
        leftovers = [item for item in loose if not pdf_stitch.looks_like_question(item)]
        raws = build_questions(job, questions) + [fragment(item) for item in leftovers]
        source_pages = [valid_pages(item, pages) for item in questions + leftovers]
        set_stage(job.id, "Checking the questions")
        area_names = assign_areas(job, raws)
        stage_candidates(
            job, dict(job.new_exam), raws, panels_of(panels), area_names, warnings=warnings, v2=True, pages=source_pages
        )
    except (pdf_prepare.PdfError, llm.LlmError) as error:
        fail(job.id, str(error))
    finally:
        pdf_archive.keep_results(job.id)
        if os.path.exists(pdf_path):
            os.unlink(pdf_path)
