from io import StringIO
from pathlib import Path
from uuid import uuid4

from django.conf import settings
from django.core.management import call_command
from django.contrib.sessions.backends.signed_cookies import SessionStore
from django.test import SimpleTestCase, override_settings

from exams.accounts import SESSION_KEY
from exams.store import catalog, questions
from exams.store.clients import create_storage, delete_storage
from exams.store.records import Exam, Panel, Provider, Question, User

FIXTURES = Path(__file__).parent / "fixtures"


class StorageTestCase(SimpleTestCase):
    """Every test gets its own tables and containers in the storage emulator, removed afterwards."""

    extra_settings = {}

    def setUp(self):
        overrides = override_settings(**{"STORAGE_PREFIX": f"t{uuid4().hex[:10]}", "AUTH_MODE": "local", **self.extra_settings})
        overrides.enable()
        self.addCleanup(overrides.disable)
        create_storage()
        self.addCleanup(delete_storage)

    def import_fixtures(self):
        call_command("import_exams", str(FIXTURES), "--skip-images", "--skip-info", stdout=StringIO())

    def make_user(self, username, role="user", maintained=(), **fields):
        user = User(id=f"local-{username}", username=username, role=role, maintained_exams=list(maintained), **fields)
        catalog.save_user(user)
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
        exam = Exam(provider=provider, slug=slug, code=code or slug.upper(), title=slug.title(), areas=[{"id": index + 1, "name": name, "position": index} for index, name in enumerate(areas)])
        catalog.save_exam(exam)
        return exam

    def add_question(self, exam, number, **fields):
        question = Question(exam=exam, number=number, **{"type": "answer_reveal", "stem": "Q?", "answer_text": "a", **fields})
        questions.save_question(question)
        catalog.recount(exam)
        return question

    def change_question(self, exam, number, **changes):
        question = questions.get_question(exam, number)
        for name, value in changes.items():
            setattr(question, name, value)
        questions.save_question(question)
        catalog.recount(exam)
        return question
