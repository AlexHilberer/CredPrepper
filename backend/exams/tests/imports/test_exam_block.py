import json

from django.test import override_settings

from exams.imports.jobs import new_exam, processing
from exams.store import catalog, files, imports
from exams.store.records import Provider
from exams.tests.imports.test_bulk_commit import AREAS
from exams.tests.support import StorageTestCase


@override_settings(FOUNDRY_ENDPOINT="fake")
class ExamBlockTests(StorageTestCase):
    def test_a_new_exam_takes_its_description_level_and_retired_flag_from_the_package(self):
        catalog.save_provider(Provider(slug="acme", name="Acme", levels=["Core", "Expert"]))
        document = {
            "format": "certprepper-questions/v2",
            "provider": "Acme",
            "exam": {
                "code": "AC-1",
                "title": "Acme Admin",
                "official_url": "https://example.com/ac-1",
                "level": "Expert",
                "description": "For admins.",
                "retired": True,
            },
            "areas": AREAS,
            "questions": [
                {
                    "type": "choice",
                    "area": AREAS[0],
                    "text": "Which?",
                    "choices": [{"text": "a", "correct": True}, {"text": "b"}],
                    "explanation": "Because.",
                }
            ],
        }
        imports.create_job(
            imports.ImportJob(
                id="j1",
                user="u",
                kind="json",
                new_exam={"provider": "acme"},
                status="processing",
                stage=processing.WAITING,
            )
        )
        files.put("imports", processing.source_name("j1"), json.dumps(document).encode(), "application/json")
        processing.process_document("j1")
        exam = new_exam.create_exam(imports.get_job("j1"))
        self.assertEqual(
            (exam.slug, exam.level, exam.description, exam.is_retired, exam.official_url),
            ("ac-1", "Expert", "For admins.", True, "https://example.com/ac-1"),
        )
        self.assertEqual(catalog.get_exam("ac-1", include_deleted=True).level, "Expert")
