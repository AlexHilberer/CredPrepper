from exams.store import attempts, embeddings, files, flags, progress, questions
from exams.store.catalog import (
    EXAM_PARTITION,
    EXAMS,
    PROVIDER_PARTITION,
    PROVIDERS,
    get_exam,
    get_provider,
    list_exams,
    save_exam,
    save_provider,
)
from exams.store.exports import EXPORTS
from exams.store.panels import PANELS
from exams.store.records import now_iso
from exams.store.tables import delete_partition, delete_row
from exams.store.users import list_users, update_user


def soft_delete_exam(slug, stamp=None):
    """Hide an exam (and so its questions) everywhere; an admin can restore it or remove it for good."""
    exam = get_exam(slug)
    if exam:
        exam.deleted_at = stamp or now_iso()
        save_exam(exam)
    return exam


def restore_exam(slug):
    exam = get_exam(slug, include_deleted=True)
    if exam:
        exam.deleted_at = ""
        save_exam(exam)
    return exam


def soft_delete_provider(slug):
    """Hide a provider together with its exams, all stamped alike so a restore brings back exactly those."""
    provider = get_provider(slug)
    if provider:
        stamp = now_iso()
        for exam in list_exams(provider=slug):
            soft_delete_exam(exam.slug, stamp)
        provider.deleted_at = stamp
        save_provider(provider)
    return provider


def restore_provider(slug):
    provider = get_provider(slug, include_deleted=True)
    if provider:
        for exam in list_exams(provider=slug, include_deleted=True):
            if exam.deleted_at == provider.deleted_at:
                restore_exam(exam.slug)
        provider.deleted_at = ""
        save_provider(provider)
    return provider


def delete_provider(slug):
    """Remove a provider for good, with every exam it ever had (deleted ones too) and its logo."""
    provider = get_provider(slug, include_deleted=True)
    for exam in list_exams(provider=slug, include_deleted=True):
        delete_exam(exam.slug)
    if provider and provider.logo:
        files.delete("uploads", provider.logo)
    delete_row(PROVIDERS, PROVIDER_PARTITION, slug)


def delete_exam(slug):
    """Remove an exam for good, with everything that points at it: questions, panels, exports,
    progress, history, images and maintainer assignments.
    """
    exam = get_exam(slug, include_deleted=True)
    if exam:
        files.delete_prefix("exports", f"{exam.provider}/{slug}/")
        files.delete_prefix("media", f"{exam.provider}/{slug}/")
        for name in questions.uploaded_images_of_exam(slug):
            files.delete("uploads", name)
    questions.delete_questions(slug)
    delete_partition(PANELS, slug)
    delete_partition(EXPORTS, slug)
    progress.delete_for_exam(slug)
    delete_partition(attempts.ATTEMPTS, slug)
    delete_partition(flags.FLAGS, slug)
    embeddings.delete_partition(slug)
    for user in list_users():
        if slug in user.maintained_exams:
            update_user(
                user.id,
                lambda stored: setattr(
                    stored, "maintained_exams", [item for item in stored.maintained_exams if item != slug]
                ),
            )
    delete_row(EXAMS, EXAM_PARTITION, slug)


def recount(exam_slug, content_changed=True):
    """Refresh the question counts kept on the exam and mark its content as changed (that is what
    triggers a new PDF).
    """
    exam = get_exam(exam_slug)
    if exam:
        rows = questions.scan(exam_slug, retired="show")
        exam.counts = {
            **questions.counts_of([row for row in rows if not row["retired"]]),
            "retired": sum(bool(row["retired"]) for row in rows),
        }
        if content_changed:
            exam.version = now_iso()
        save_exam(exam)
    return exam
