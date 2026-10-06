from azure.core.exceptions import ResourceNotFoundError

from . import attempts, files, progress, questions
from .clients import table
from .documents import decode, encode
from .records import Exam, Panel, Provider, User, now_iso

PROVIDERS, EXAMS, PANELS, USERS, EXPORTS = "providers", "exams", "panels", "users", "exports"
PROVIDER_PARTITION, EXAM_PARTITION, USER_PARTITION = "p", "e", "u"
BATCH_SIZE = 100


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


def list_providers():
    return sorted(list_records(PROVIDERS, PROVIDER_PARTITION, Provider), key=lambda provider: provider.name.lower())


def get_provider(slug):
    return get_record(PROVIDERS, PROVIDER_PARTITION, slug, Provider)


def save_provider(provider):
    table(PROVIDERS).upsert_entity(encode(PROVIDER_PARTITION, provider.slug, provider.to_dict()), mode="replace")


def delete_provider(slug):
    for exam in list_exams(provider=slug):
        delete_exam(exam.slug)
    delete_row(PROVIDERS, PROVIDER_PARTITION, slug)


def list_exams(provider=None):
    exams = list_records(EXAMS, EXAM_PARTITION, Exam)
    return sorted((exam for exam in exams if provider in (None, exam.provider)), key=lambda exam: exam.code)


def get_exam(slug):
    return get_record(EXAMS, EXAM_PARTITION, slug, Exam)


def save_exam(exam):
    table(EXAMS).upsert_entity(encode(EXAM_PARTITION, exam.slug, exam.to_dict()), mode="replace")


def delete_exam(slug):
    exam = get_exam(slug)
    if exam:
        files.delete_prefix("exports", f"{exam.provider}/{slug}/")
    questions.delete_questions(slug)
    delete_partition(PANELS, slug)
    delete_partition(EXPORTS, slug)
    progress.delete_for_exam(slug)
    delete_partition(attempts.ATTEMPTS, slug)
    delete_row(EXAMS, EXAM_PARTITION, slug)


def list_panels(exam_slug):
    return list_records(PANELS, exam_slug, Panel)


def get_panel(exam_slug, panel_id):
    return get_record(PANELS, exam_slug, panel_id, Panel)


def save_panel(panel):
    table(PANELS).upsert_entity(encode(panel.exam, panel.id, panel.to_dict()), mode="replace")


def list_users():
    return sorted(list_records(USERS, USER_PARTITION, User), key=lambda user: user.username.lower())


def get_user(user_id):
    return get_record(USERS, USER_PARTITION, user_id, User)


def find_user(username):
    return next((user for user in list_users() if user.username.lower() == username.lower()), None)


def save_user(user):
    table(USERS).upsert_entity(encode(USER_PARTITION, user.id, user.to_dict()), mode="replace")


def recount(exam_slug):
    """Refresh the question counts kept on the exam and mark its content as changed (that is what triggers a new PDF)."""
    exam = get_exam(exam_slug)
    if exam:
        exam.counts = questions.counts_of(questions.scan(exam_slug))
        exam.version = now_iso()
        save_exam(exam)
    return exam
