from unittest import mock

from exams.questions import flags
from exams.store import catalog, lifecycle, mcp_vault, questions
from exams.store import flags as flag_store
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
        with mock.patch.object(questions, "query_by_rows", wraps=questions.query_by_rows) as read:
            flags.live([self.flag(2), self.flag(6)], {"az-1": self.exam})
        self.assertEqual(read.call_count, 1)
        self.assertEqual(read.call_args.args[2], ["000002", "000006"])


class ScanFilterTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.add_exam("az-1", areas=["Storage"])
        self.add_exam("az-2", areas=["Storage"])
        self.add_question("az-1", 1, created_by="ann", status="Verified", verified_at="2026-01-01T00:00:00Z", area_id=1)
        self.add_question("az-1", 2, status="Unverified", area_id=1, type="single")
        self.add_question("az-1", 3, area_id=0, type="single")
        self.add_question("az-2", 1, created_by="bob", area_id=1, type="single")
        self.add_question("az-2", 2, area_id=1, type="single", deleted_at="2026-01-02T00:00:00Z")
        self.add_question("az-2", 3, area_id=1, type="single", retired=True, created_by="bob")

    def refs(self, rows):
        return [(row["exam"], row["number"]) for row in rows]

    def test_created_by_set_spans_exams_and_hides_retired(self):
        self.assertEqual(self.refs(questions.scan(created_by_set=True)), [("az-1", 1), ("az-2", 1)])

    def test_verified_at_set(self):
        self.assertEqual(self.refs(questions.scan(verified_at_set=True)), [("az-1", 1)])

    def test_status_within_an_exam(self):
        self.assertEqual(self.refs(questions.scan("az-1", status="Unverified")), [("az-1", 2)])

    def test_deleted_only_lists_just_the_deleted_rows(self):
        self.assertEqual(self.refs(questions.scan(deleted_only=True)), [("az-2", 2)])

    def test_area_unset_or_type_matches_either(self):
        self.assertEqual(self.refs(questions.scan(area_unset_or_type="answer_reveal")), [("az-1", 1), ("az-1", 3)])


class VaultRowsTests(StorageTestCase):
    def test_rows_filter_by_user_kind_and_client(self):
        mcp_vault.put(mcp_vault.TOKENS, "a", {}, user="u1", kind="refresh", client="c1")
        mcp_vault.put(mcp_vault.TOKENS, "b", {}, user="u1", kind="access", client="c2")
        mcp_vault.put(mcp_vault.TOKENS, "c", {}, user="u2", kind="refresh", client="c1")
        rows = lambda **filters: sorted(row["row"] for row in mcp_vault.rows_of(mcp_vault.TOKENS, **filters))
        self.assertEqual(rows(user="u1"), ["a", "b"])
        self.assertEqual(rows(user="u1", kind="refresh"), ["a"])
        self.assertEqual(rows(user="u1", client="c2"), ["b"])


class AllFlagsTests(StorageTestCase):
    def test_all_rows_spans_exams_newest_first(self):
        for exam, created in (("az-1", "2026-01-01"), ("az-2", "2026-01-02")):
            flag_store.save_flag(
                Flag(
                    id="f",
                    exam=exam,
                    number=1,
                    user="u",
                    kind="other",
                    reason="x",
                    username="u",
                    status="open",
                    created_at=created,
                )
            )
        self.assertEqual([flag.exam for flag in flag_store.all_rows()], ["az-2", "az-1"])


class ReadPathTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.add_exam("az-1", areas=["Storage"])
        self.add_exam("az-2", areas=["Storage"])
        for number in range(1, 4):
            self.add_question("az-1", number, stem=f"Stem {number}")
        self.add_question("az-2", 1, stem="Other exam")

    def test_fetch_exam_returns_only_the_wanted_numbers_of_that_exam(self):
        found = questions.fetch_exam("az-1", [1, 3, 9])
        self.assertEqual({number: question.stem for number, question in found.items()}, {1: "Stem 1", 3: "Stem 3"})
        self.assertTrue(all(question.version for question in found.values()))

    def test_a_lean_scan_has_the_columns_the_presets_read_and_leaves_the_others_empty(self):
        row = questions.scan("az-1", columns=questions.LEAN_COLUMNS)[0]
        self.assertEqual((row["exam"], row["number"], row["retired"]), ("az-1", 1, False))
        self.assertIsNone(row["created_at"])

    def test_fetch_rows_uses_one_partition_query_for_many_rows(self):
        from exams.questions.lookups import fetch_rows

        rows = questions.scan("az-1")
        with mock.patch.object(questions, "FETCH_SIZE", 2), mock.patch.object(
            questions, "fetch", side_effect=AssertionError("point lookups")
        ):
            self.assertEqual([row["number"] for row, _ in fetch_rows("az-1", rows)], [1, 2, 3])
        self.assertEqual([row["number"] for row, _ in fetch_rows("az-1", rows[:2])], [1, 2])
