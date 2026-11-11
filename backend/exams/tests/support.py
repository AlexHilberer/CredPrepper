from io import StringIO
from pathlib import Path
from unittest import skipIf
from uuid import uuid4

from django.conf import settings
from django.contrib.sessions.backends.signed_cookies import SessionStore
from django.core.management import call_command
from django.test import SimpleTestCase, override_settings

from exams.accounts.identity import SESSION_KEY
from exams.store import catalog, imports, lifecycle, questions
from exams.store import sql as sql_store
from exams.store import users as user_store
from exams.store.clients import (
    CONTAINERS,
    QUEUES,
    TABLES,
    blob_service,
    container_name,
    create_storage,
    queue,
    queue_service,
    table_name,
    table_service,
)
from exams.store.records import Exam, Question, User

FIXTURES = Path(__file__).parent / "fixtures"


def table_only(test):
    """Skip a test that reads or writes Table Storage directly when the SQL store is selected."""
    return skipIf(settings.STORE_BACKEND == "sql", "reads or writes Table Storage directly")(test)


FIXTURES_LEGACY = Path(__file__).parent / "fixtures_legacy"


def delete_storage():
    for name in TABLES:
        table_service().delete_table(table_name(name))
    for name in CONTAINERS:
        blob_service().delete_container(container_name(name))
    for name in QUEUES:
        queue_service().delete_queue(container_name(name))


class StorageTestCase(SimpleTestCase):
    """Every test gets its own tables and containers in the storage emulator, removed afterwards."""

    extra_settings = {}
    databases = {"default"} if settings.STORE_BACKEND == "sql" else set()

    def setUp(self):
        overrides = override_settings(
            **{"STORAGE_PREFIX": f"t{uuid4().hex[:10]}", "AUTH_MODE": "local", **self.extra_settings}
        )
        overrides.enable()
        self.addCleanup(overrides.disable)
        create_storage()
        self.addCleanup(delete_storage)
        if settings.STORE_BACKEND == "sql":
            sql_store.clear_all()
            self.addCleanup(sql_store.clear_all)

    def import_fixtures(self, replace=False):
        if catalog.get_exam("demo-100") and not replace:
            return
        admin = self.make_user("fixture-admin", "admin")
        call_command(
            "upload_packages",
            str(FIXTURES),
            "--inline",
            "--auto-approve",
            "--admin",
            admin.username,
            *(["--replace"] if replace else []),
            stdout=StringIO(),
        )
        user_store.delete_user(admin.id)
        queue(imports.QUEUE).clear_messages()
        # Workaround: an upload needs an area, a text answer and a user, so the legacy shape is restored after the load.
        for number in (1, 2, 3):
            self.change_question("demo-100", number, created_by="", verified_by="", created_at="", verified_at="")
        if not replace:
            self.change_question("demo-100", 2, area_id=0)
            self.change_question("demo-100", 3, answer_text="![Answer image](images/demo-100-q3-answer.png)")

    def make_user(self, username, role="user", maintained=(), **fields):
        user = User(id=f"local-{username}", username=username, role=role, maintained_exams=list(maintained), **fields)
        user_store.save_user(user)
        return user

    def login(self, user):
        session = SessionStore()
        session[SESSION_KEY] = user.id
        session.save()
        self.client.cookies[settings.SESSION_COOKIE_NAME] = session.session_key

    def logout(self):
        self.client.cookies.clear()

    def area_id(self, name, exam="demo-100"):
        return next(area["id"] for area in catalog.get_exam(exam).areas if area["name"] == name)

    def add_exam(self, slug, code=None, provider="microsoft", areas=()):
        exam = Exam(
            provider=provider,
            slug=slug,
            code=code or slug.upper(),
            title=slug.title(),
            areas=[{"id": index + 1, "name": name, "position": index} for index, name in enumerate(areas)],
        )
        catalog.save_exam(exam)
        return exam

    def add_question(self, exam, number, **fields):
        question = Question(
            exam=exam, number=number, **{"type": "answer_reveal", "stem": "Q?", "answer_text": "a", **fields}
        )
        questions.save_question(question)
        lifecycle.recount(exam)
        return question

    def change_question(self, exam, number, **changes):
        question = questions.get_question(exam, number)
        for name, value in changes.items():
            setattr(question, name, value)
        questions.save_question(question)
        lifecycle.recount(exam)
        return question
