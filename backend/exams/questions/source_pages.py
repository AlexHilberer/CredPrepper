"""The PDF pages a question was read from, kept only while a reviewer still has to check it.

Copied at commit, removed once the question is verified or deleted. Each question owns its copies under
`sources/<exam>/<number>/` in the uploads container, so nothing is shared and removal needs no bookkeeping.
"""

from django.conf import settings

from exams.store import files
from exams.store.import_files import page_blob


def folder(exam_slug, number):
    return f"sources/{exam_slug}/{number}/"


def name_of(exam_slug, number, page):
    return f"{folder(exam_slug, number)}p{page:04d}.jpg"


def links_for(exam_slug, number, pages):
    """[{page, url}] the question will show; the copies are made by `copy_pages`."""
    return [{"page": page, "url": f"{settings.UPLOAD_URL}{name_of(exam_slug, number, page)}"} for page in pages]


def copy_pages(job_id, question):
    """Copies the page renders the question links to from the import's staging area (repeatable); a
    page that is missing is skipped.
    """
    for entry in question.source_pages:
        data = files.get("imports", page_blob(job_id, entry["page"], "jpg"))
        if data is not None:
            files.put("uploads", name_of(question.exam, question.number, entry["page"]), data, "image/jpeg")


def release(question):
    """Removes the question's source pages (and forgets them); True when there were any. The caller
    saves the question.
    """
    if not question.source_pages and not question.source_file:
        return False
    files.delete_prefix("uploads", folder(question.exam, question.number))
    question.source_pages, question.source_file = [], ""
    return True
