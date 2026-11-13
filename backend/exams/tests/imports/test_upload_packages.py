import json
import tempfile
from io import StringIO
from pathlib import Path
from unittest import mock

from django.core.management import CommandError, call_command
from django.test import override_settings

from exams.store import catalog, imports, questions
from exams.store.records import Provider
from exams.tests.imports.test_bulk_commit import AREAS
from exams.tests.support import StorageTestCase


def write_package(root, provider, slug, count=2):
    folder = Path(root) / provider / slug
    folder.mkdir(parents=True)
    document = {
        "format": "certprepper-questions/v2",
        "provider": "Acme",
        "exam": {"code": slug.upper(), "title": "Acme Admin", "level": "Expert", "description": "For admins."},
        "areas": AREAS,
        "case_studies": [{"id": "cs", "kind": "case_study", "title": "Contoso", "html": "<p>Overview</p>"}],
        "questions": [
            {
                "type": "choice",
                "area": AREAS[number % 3],
                "text": f"Which service number {number}?",
                "choices": [{"text": "one", "correct": True}, {"text": "two"}],
                "explanation": "Because.",
                "source_number": number,
                **({"case_study": "cs"} if number == 1 else {}),
            }
            for number in range(1, count + 1)
        ],
    }
    (folder / "exam.json").write_text(json.dumps(document))


@override_settings(FOUNDRY_ENDPOINT="fake")
class UploadPackagesTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.boss = self.make_user("boss", "admin")
        self.root = tempfile.mkdtemp()
        write_package(self.root, "acme", "ac-1")
        (Path(self.root) / "providers.json").write_text(
            json.dumps({"acme": {"name": "Acme", "levels": ["Core", "Expert"]}})
        )

    def run_command(self, *args):
        out = StringIO()
        call_command("upload_packages", self.root, "--inline", "--auto-approve", "--admin", "boss", *args, stdout=out)
        return out.getvalue()

    def test_a_package_becomes_an_exam_with_verified_questions_and_its_provider_levels(self):
        self.run_command()
        provider = catalog.get_provider("acme")
        exam = catalog.get_exam("ac-1")
        self.assertEqual((provider.name, provider.levels), ("Acme", ["Core", "Expert"]))
        self.assertEqual((exam.level, exam.description, exam.provider), ("Expert", "For admins.", "acme"))
        rows = questions.scan("ac-1", retired="show")
        self.assertEqual(sorted(row["number"] for row in rows), [1, 2])
        question = questions.get_question("ac-1", 1)
        self.assertEqual((question.status, question.loaded_by, question.panel_kind), ("Verified", "boss", "case_study"))

    def test_an_existing_exam_is_skipped_unless_replace_is_given(self):
        self.run_command()
        self.assertIn("exists", self.run_command())
        self.assertEqual(len(imports.list_jobs(None)), 1)
        self.run_command("--replace")
        self.assertEqual(len(questions.scan("ac-1", retired="show")), 2)
        self.assertEqual(len(imports.list_jobs(None)), 2)

    def test_no_match_is_stored_on_the_job(self):
        self.run_command("--no-match")
        self.assertTrue(imports.list_jobs(None)[0].no_match)

    def test_an_exam_with_an_unfinished_job_is_not_queued_twice(self):
        out = StringIO()
        call_command("upload_packages", self.root, "--auto-approve", "--admin", "boss", stdout=out)
        again = StringIO()
        call_command("upload_packages", self.root, "--auto-approve", "--admin", "boss", stdout=again)
        self.assertIn("already queued", again.getvalue())
        self.assertEqual(len(imports.list_jobs(None)), 1)

    def test_a_package_without_an_exam_code_is_refused_with_a_message(self):
        document = json.loads((Path(self.root) / "acme" / "ac-1" / "exam.json").read_text())
        del document["exam"]["code"]
        (Path(self.root) / "acme" / "ac-1" / "exam.json").write_text(json.dumps(document))
        self.assertIn("no exam code", self.run_command())
        self.assertEqual(imports.list_jobs(None), [])

    def test_levels_missing_from_an_existing_provider_are_added(self):
        catalog.save_provider(Provider(slug="acme", name="Acme", levels=["Core"]))
        self.run_command()
        self.assertEqual(catalog.get_provider("acme").levels, ["Core", "Expert"])


class OnlyNewOptionTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.boss = self.make_user("boss", "admin")
        self.root = tempfile.mkdtemp()
        write_package(self.root, "acme", "ac-1")
        (Path(self.root) / "providers.json").write_text(json.dumps({"acme": {"name": "Acme", "levels": ["Core"]}}))
        call_command("upload_packages", self.root, "--inline", "--auto-approve", "--admin", "boss", stdout=StringIO())

    def run_command(self, *args):
        out = StringIO()
        call_command("upload_packages", self.root, "--admin", "boss", *args, stdout=out)
        return out.getvalue()

    def test_an_existing_exam_is_skipped_without_the_option(self):
        self.assertIn("exists, skipped", self.run_command())

    def test_with_the_option_an_existing_exam_gets_a_job_that_only_adds_new_questions(self):
        self.assertIn("job", self.run_command("--only-new"))
        job = next(job for job in imports.list_jobs(None) if job.status == "processing")
        self.assertEqual((job.exam, job.mode, job.only_new), ("ac-1", "add", True))

    def test_the_option_needs_the_duplicate_check(self):
        with self.assertRaises(CommandError):
            self.run_command("--only-new", "--no-match")


class MaxParallelTests(StorageTestCase):
    def test_a_new_job_waits_until_a_slot_is_free(self):
        boss = self.make_user("boss", "admin")
        root = tempfile.mkdtemp()
        write_package(root, "acme", "ac-1")
        write_package(root, "acme", "ac-2")
        (Path(root) / "providers.json").write_text(json.dumps({"acme": {"name": "Acme", "levels": ["Core"]}}))

        def finish_first_job(seconds):
            first = next(job for job in imports.list_jobs(None) if job.status == "processing")
            imports.update_job(first.id, lambda job: setattr(job, "status", "done"))

        with mock.patch("exams.management.commands.upload_packages.time.sleep", side_effect=finish_first_job) as sleep:
            call_command(
                "upload_packages",
                root,
                "--auto-approve",
                "--admin",
                boss.username,
                "--max-parallel",
                "1",
                stdout=StringIO(),
            )
        self.assertEqual(sleep.call_count, 1)
        self.assertEqual(len(imports.list_jobs(None)), 2)
