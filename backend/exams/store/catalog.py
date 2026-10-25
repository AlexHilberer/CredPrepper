from azure.core.exceptions import ResourceNotFoundError

from . import attempts, files, flags, progress, questions
from .clients import table
from .concurrency import modify_record
from .documents import decode, encode
from .records import Exam, Panel, Provider, User, now_iso

PROVIDERS, EXAMS, PANELS, USERS, EXPORTS = "providers", "exams", "panels", "users", "exports"
PROVIDER_PARTITION, EXAM_PARTITION, USER_PARTITION = "p", "e", "u"
BATCH_SIZE = 100
FETCH_SIZE = 40
PANEL_COLUMNS = ("kind", "title", "ref")


def get_record(table_key, partition, row, record_class):
    try:
        return record_class.from_dict(decode(table(table_key).get_entity(partition, row)))
    except ResourceNotFoundError:
        return None


def list_records(table_key, partition, record_class):
    rows = table(table_key).query_entities("PartitionKey eq @partition", parameters={"partition": partition})
    return [record_class.from_dict(decode(row)) for row in rows]


def delete_partition(table_key, partition):
    client = table(table_key)
    keys = [row["RowKey"] for row in client.query_entities("PartitionKey eq @partition", parameters={"partition": partition}, select=["RowKey"])]
    for start in range(0, len(keys), BATCH_SIZE):
        client.submit_transaction([("delete", {"PartitionKey": partition, "RowKey": key}) for key in keys[start:start + BATCH_SIZE]])


def delete_row(table_key, partition, row):
    try:
        table(table_key).delete_entity(partition, row)
    except ResourceNotFoundError:
        pass


def visible(record, include_deleted):
    return record if record is not None and (include_deleted or not record.deleted_at) else None


def list_providers(include_deleted=False):
    providers = list_records(PROVIDERS, PROVIDER_PARTITION, Provider)
    return sorted((provider for provider in providers if include_deleted or not provider.deleted_at), key=lambda provider: provider.name.lower())


def get_provider(slug, include_deleted=False):
    return visible(get_record(PROVIDERS, PROVIDER_PARTITION, slug, Provider), include_deleted)


def save_provider(provider):
    table(PROVIDERS).upsert_entity(encode(PROVIDER_PARTITION, provider.slug, provider.to_dict()), mode="replace")


def list_exams(provider=None, include_deleted=False):
    exams = list_records(EXAMS, EXAM_PARTITION, Exam)
    return sorted((exam for exam in exams if provider in (None, exam.provider) and (include_deleted or not exam.deleted_at)), key=lambda exam: exam.code)


def get_exam(slug, include_deleted=False):
    return visible(get_record(EXAMS, EXAM_PARTITION, slug, Exam), include_deleted)


def save_exam(exam):
    table(EXAMS).upsert_entity(encode(EXAM_PARTITION, exam.slug, exam.to_dict()), mode="replace")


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
    """Remove an exam for good, with everything that points at it: questions, panels, exports, progress, history, images and maintainer assignments."""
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
    for user in list_users():
        if slug in user.maintained_exams:
            update_user(user.id, lambda stored: setattr(stored, "maintained_exams", [item for item in stored.maintained_exams if item != slug]))
    delete_row(EXAMS, EXAM_PARTITION, slug)


def list_panels(exam_slug):
    return list_records(PANELS, exam_slug, Panel)


def list_panel_summaries(exam_slug):
    """Panels without their texts (id, kind, title, ref); rows stored before the light columns existed are read in full."""
    rows = table(PANELS).query_entities("PartitionKey eq @partition", parameters={"partition": exam_slug}, select=["RowKey", *PANEL_COLUMNS])
    return [
        Panel(exam=exam_slug, id=row["RowKey"], kind=row["kind"], ref=row["ref"], title=row["title"]) if "title" in row else get_panel(exam_slug, row["RowKey"])
        for row in rows
    ]


def get_panels(exam_slug, panel_ids):
    """The full panels with these ids, keyed by id."""
    found, ids = {}, sorted(panel_ids)
    for start in range(0, len(ids), FETCH_SIZE):
        group = ids[start:start + FETCH_SIZE]
        parameters = {"partition": exam_slug, **{f"r{index}": panel_id for index, panel_id in enumerate(group)}}
        wanted = " or ".join(f"RowKey eq @r{index}" for index in range(len(group)))
        for row in table(PANELS).query_entities(f"PartitionKey eq @partition and ( {wanted} )", parameters=parameters):
            panel = Panel.from_dict(decode(row))
            found[panel.id] = panel
    return found


def get_panel(exam_slug, panel_id):
    return get_record(PANELS, exam_slug, panel_id, Panel)


def delete_panel(exam_slug, panel_id):
    delete_row(PANELS, exam_slug, panel_id)


def save_panel(panel):
    columns = {name: getattr(panel, name) for name in PANEL_COLUMNS}
    table(PANELS).upsert_entity(encode(panel.exam, panel.id, panel.to_dict(), columns), mode="replace")


def list_users():
    return sorted(list_records(USERS, USER_PARTITION, User), key=lambda user: user.username.lower())


def get_user(user_id):
    return get_record(USERS, USER_PARTITION, user_id, User)


def find_user(username):
    return next((user for user in list_users() if user.username.lower() == username.lower()), None)


def update_user(user_id, change, create=None):
    """Change a stored user in place (`change(user)`), safe against concurrent saves; `create()` makes the user if missing. Returns the stored user."""
    return modify_record(table(USERS), USER_PARTITION, user_id, User, change, create)


def save_user(user):
    table(USERS).upsert_entity(encode(USER_PARTITION, user.id, user.to_dict()), mode="replace")


def recount(exam_slug, content_changed=True):
    """Refresh the question counts kept on the exam and mark its content as changed (that is what triggers a new PDF)."""
    exam = get_exam(exam_slug)
    if exam:
        exam.counts = {**questions.counts_of(questions.scan(exam_slug)), "retired": len(questions.scan(exam_slug, retired="only"))}
        if content_changed:
            exam.version = now_iso()
        save_exam(exam)
    return exam
