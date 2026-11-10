from exams.store import imports
from exams.tests.support import StorageTestCase


def item(job, index, category="clean", decision="pending", matches=()):
    return imports.ImportItem(
        job=job,
        index=index,
        data={"type": "multiple_choice", "stem": f"Question {index}"},
        category=category,
        decision=decision,
        matches=list(matches),
    )


class ImportStoreTests(StorageTestCase):
    def test_a_job_is_stored_and_updated(self):
        imports.create_job(imports.ImportJob(id="j1", user="ann", kind="json", filename="dump.json"))
        imports.update_job("j1", lambda job: setattr(job, "status", "processing"))
        job = imports.get_job("j1")
        self.assertEqual((job.user, job.status, job.filename), ("ann", "processing", "dump.json"))
        self.assertIsNone(imports.get_job("missing"))

    def test_jobs_are_listed_newest_first_and_per_user(self):
        for job_id, user, created in (
            ("a", "ann", "2026-01-01"),
            ("b", "bob", "2026-01-03"),
            ("c", "ann", "2026-01-02"),
        ):
            imports.create_job(imports.ImportJob(id=job_id, user=user, created_at=created))
        self.assertEqual([job.id for job in imports.list_jobs()], ["b", "c", "a"])
        self.assertEqual([job.id for job in imports.list_jobs("ann")], ["c", "a"])

    def test_items_survive_a_round_trip_with_their_matches(self):
        imports.save_items([item("j1", 0, matches=[{"number": 7, "score": 0.91}, {"number": 3, "score": 0.5}])])
        stored = imports.get_item("j1", 0)
        self.assertEqual(stored.data["stem"], "Question 0")
        self.assertEqual(stored.top_score, 0.91)

    def test_many_items_are_saved_in_batches_and_fetched_by_index(self):
        imports.save_items([item("j1", index) for index in range(230)])
        self.assertEqual(len(imports.scan_items("j1")), 230)
        found = imports.fetch_items("j1", [0, 99, 100, 229])
        self.assertEqual(sorted(found), [0, 99, 100, 229])
        self.assertEqual(found[229].data["stem"], "Question 229")

    def test_the_summary_counts_categories_of_the_undecided_and_all_decisions(self):
        imports.save_items(
            [
                item("j1", 0),
                item("j1", 1, "attention"),
                item("j1", 2, "duplicate"),
                item("j1", 3, "clean", "accepted"),
                item("j1", 4, "attention", "discarded"),
            ]
        )
        self.assertEqual(
            imports.summary("j1"),
            {
                "total": 5,
                "clean": 1,
                "attention": 1,
                "duplicate": 1,
                "pending": 3,
                "accepted": 1,
                "discarded": 1,
                "added": 0,
                "incomplete": 0,
                "reveal": 0,
            },
        )

    def test_updating_an_item_updates_its_light_columns(self):
        imports.save_items([item("j1", 0, "attention")])
        imports.update_item(
            "j1", 0, lambda stored: (setattr(stored, "decision", "accepted"), setattr(stored, "category", "clean"))
        )
        self.assertEqual(imports.scan_items("j1")[0]["decision"], "accepted")
        self.assertEqual(imports.scan_items("j1")[0]["category"], "clean")

    def test_deleting_a_job_removes_its_items(self):
        imports.create_job(imports.ImportJob(id="j1", user="ann"))
        imports.save_items([item("j1", 0)])
        imports.save_items([item("j2", 0)])
        imports.delete_job("j1")
        self.assertIsNone(imports.get_job("j1"))
        self.assertEqual(imports.scan_items("j1"), [])
        self.assertEqual(len(imports.scan_items("j2")), 1)
