from unittest import mock

from exams.questions import flags
from exams.store import catalog, lifecycle, questions
from exams.store.records import Flag
from exams.tests.support import StorageTestCase


class RecountTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.add_exam("az-1", areas=["Storage"])
        for number in range(1, 6):
            self.add_question("az-1", number, status="Verified" if number <= 3 else "Unverified")
        self.change_question("az-1", 2, retired=True)
        self.change_question("az-1", 5, deleted_at="2026-01-01T00:00:00Z")

    def test_counts_cover_the_visible_questions_and_the_retired_ones_separately(self):
        counts = catalog.get_exam("az-1").counts
        self.assertEqual(
            (counts["questions"], counts["Verified"], counts["Unverified"], counts["retired"]), (3, 2, 1, 1)
        )

    def test_a_recount_reads_the_exam_once(self):
        with mock.patch.object(questions, "scan", wraps=questions.scan) as scan:
            lifecycle.recount("az-1")
        self.assertEqual(scan.call_count, 1)

    def test_a_recount_marks_the_content_as_changed_only_when_asked(self):
        before = catalog.get_exam("az-1").version
        lifecycle.recount("az-1", content_changed=False)
        self.assertEqual(catalog.get_exam("az-1").version, before)
        lifecycle.recount("az-1")
        self.assertNotEqual(catalog.get_exam("az-1").version, before)


class LightRowsTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.add_exam("az-1", areas=["Storage"])
        for number in range(1, 96):
            self.add_question("az-1", number)
        self.change_question("az-1", 50, deleted_at="2026-01-01T00:00:00Z")

    def test_only_the_asked_questions_come_back_deleted_ones_included_and_in_chunks(self):
        wanted = list(range(10, 100, 2))
        rows = questions.light_rows("az-1", wanted)
        self.assertEqual(sorted(row["number"] for row in rows), [number for number in wanted if number <= 95])
        self.assertTrue(next(row for row in rows if row["number"] == 50)["deleted_at"])

    def test_nothing_asked_nothing_read(self):
        with mock.patch.object(questions, "scan") as scan:
            self.assertEqual(questions.light_rows("az-1", []), [])
        scan.assert_not_called()


class OpenFlagTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.exam = self.add_exam("az-1", areas=["Storage"])
        for number in range(1, 8):
            self.add_question("az-1", number)
        self.change_question("az-1", 3, deleted_at="2026-01-01T00:00:00Z")

    def flag(self, number):
        return Flag(
            id=f"f{number}",
            exam="az-1",
            number=number,
            user="u",
            kind="other",
            reason="x",
            username="u",
            status="open",
            created_at=f"2026-01-0{number}T00:00:00Z",
        )

    def test_flags_on_deleted_questions_or_missing_exams_are_dropped(self):
        found = flags.live(
            [self.flag(2), self.flag(3), Flag(**{**self.flag(4).__dict__, "exam": "gone"})], {"az-1": self.exam}
        )
        self.assertEqual([flag.number for flag in found], [2])

    def test_only_the_flagged_questions_are_read_never_the_whole_exam(self):
        with mock.patch.object(questions, "scan", wraps=questions.scan) as scan:
            flags.live([self.flag(2), self.flag(6)], {"az-1": self.exam})
        self.assertEqual(scan.call_count, 1)
        self.assertIn("RowKey eq", scan.call_args.kwargs["where"])
