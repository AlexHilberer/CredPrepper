from exams.imports.jobs import state
from exams.store import imports
from exams.tests.support import StorageTestCase


class JobStateTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        imports.create_job(imports.ImportJob(id="j", user="u", kind="zip", status="processing"))
        imports.save_items([imports.ImportItem(job="j", index=0, data={}, decision="pending")])

    def test_assign_sets_every_field(self):
        job = imports.get_job("j")
        state.assign(job, status="review", error="x")
        self.assertEqual((job.status, job.error), ("review", "x"))

    def test_set_fields_stores_them(self):
        state.set_fields("j", status="failed", error="boom")
        job = imports.get_job("j")
        self.assertEqual((job.status, job.error), ("failed", "boom"))

    def test_set_decision_only_while_pending(self):
        state.set_decision_if_pending("j", 0, "accepted")
        state.set_decision_if_pending("j", 0, "discarded")
        self.assertEqual(imports.get_item("j", 0).decision, "accepted")

    def test_set_item_fields_stores_them(self):
        state.set_item_fields("j", 0, decision="added", number=7)
        item = imports.get_item("j", 0)
        self.assertEqual((item.decision, item.number), ("added", 7))

    def test_every_tenth_step_reports_progress(self):
        report = state.progress_every("j", "Step {done} of {total}")
        for done in (3, 10, 11):
            report(done, 20)
        job = imports.get_job("j")
        self.assertEqual((job.stage, job.done, job.total), ("Step 10 of 20", 10, 20))
