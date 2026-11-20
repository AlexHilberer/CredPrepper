from datetime import datetime, timedelta, timezone
from io import StringIO
from unittest import mock

from django.core.management import call_command
from django.test import override_settings

from exams.ai import budget, embeddings, llm
from exams.imports.jobs import access, processing
from exams.imports.pdf import job as pdf_job
from exams.questions import verification
from exams.store import checks, files, imports
from exams.store.records import QuestionCheck
from exams.tests.support import StorageTestCase, example_zip


def refuse(*_):
    raise budget.BudgetExhausted()


@override_settings(FOUNDRY_ENDPOINT="fake")
class BudgetImportTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.add_exam("dp-700", areas=["Implement and manage an analytics solution", "Ingest and transform data"])

    def job(self, job_id, status="processing", reason="", updated_at=None):
        imports.create_job(
            imports.ImportJob(
                id=job_id,
                user="ann",
                kind="zip",
                exam="dp-700",
                status=status,
                stage=processing.WAITING,
                reason=reason,
                **({"updated_at": updated_at} if updated_at else {}),
            )
        )
        files.put("imports", processing.source_name(job_id), example_zip(), "application/zip")

    def test_an_import_that_meets_the_budget_fails_with_the_reason_and_the_date(self):
        self.job("j1")
        imports.enqueue("j1")
        with mock.patch.object(llm, "FAKE_HANDLER", refuse):
            call_command("process_imports", "--once", stdout=StringIO())
        job = imports.get_job("j1")
        self.assertEqual((job.status, job.reason), ("failed", "budget"))
        self.assertIn("continues automatically on", job.error)

    def test_a_job_that_failed_for_another_reason_has_no_reason(self):
        self.job("j1")
        processing.fail("j1", "No questions were found.")
        self.assertEqual(imports.get_job("j1").reason, "")

    def test_resuming_queues_only_budget_failures_from_before_the_last_reset(self):
        before = (budget.last_reset(datetime.now(timezone.utc)) - timedelta(days=1)).isoformat()
        after = datetime.now(timezone.utc).isoformat()
        self.job("old", "failed", "budget", before)
        self.job("fresh", "failed", "budget", after)
        self.job("other", "failed", "", before)
        out = StringIO()
        call_command("resume_budget_jobs", stdout=out)
        self.assertEqual(imports.get_job("old").status, "processing")
        self.assertEqual(imports.get_job("old").reason, "")
        self.assertEqual(imports.get_job("fresh").status, "failed")
        self.assertEqual(imports.get_job("other").status, "failed")
        self.assertIn("Resumed 1", out.getvalue())

    def test_a_job_that_meets_the_budget_again_is_not_resumed_twice(self):
        before = (budget.last_reset(datetime.now(timezone.utc)) - timedelta(days=1)).isoformat()
        self.job("j1", "failed", "budget", before)
        call_command("resume_budget_jobs", stdout=StringIO())
        with mock.patch.object(llm, "FAKE_HANDLER", refuse):
            call_command("process_imports", "--once", stdout=StringIO())
        call_command("resume_budget_jobs", stdout=StringIO())
        self.assertEqual(imports.get_job("j1").status, "failed")

    def test_a_parallel_step_re_raises_the_budget_and_skips_the_tasks_still_waiting(self):
        calls = []

        def work(task):
            calls.append(task)
            raise budget.BudgetExhausted()

        with mock.patch.object(pdf_job, "WORKERS", 1), self.assertRaises(budget.BudgetExhausted):
            pdf_job.run_parallel("j1", "Reading", work, [1, 2, 3, 4])
        self.assertEqual(calls, [1])

    def test_the_job_data_carries_the_reason_unless_the_job_is_stalled(self):
        self.job("j1", "failed", "budget")
        data = access.job_data(imports.get_job("j1"))
        self.assertEqual((data["status"], data["reason"]), ("failed", "budget"))

    def test_resuming_queues_the_checks_the_budget_stopped_and_embeds_what_is_missing(self):
        self.add_question("dp-700", 1)
        reset = datetime.now(timezone.utc) - timedelta(hours=1)
        old = (reset - timedelta(hours=1)).isoformat()
        for number, note in [(1, budget.CHECK_NOTE), (2, "The check failed: boom")]:
            checks.save_check(
                QuestionCheck(exam="dp-700", number=number, verdict="failed", explanation=note, checked_at=old)
            )
        with (
            mock.patch.object(budget, "last_reset", return_value=reset),
            mock.patch.object(verification, "enqueue") as enqueue,
            mock.patch.object(embeddings, "refresh_exam", return_value={"embedded": 3, "failed": 0}) as refresh,
        ):
            out = StringIO()
            call_command("resume_budget_jobs", stdout=out)
        enqueue.assert_called_once_with("dp-700", [1])
        refresh.assert_called_once_with("dp-700")
        self.assertIn("Queued 1 verifier check(s)", out.getvalue())
        self.assertIn("Embedded 3 question(s)", out.getvalue())
