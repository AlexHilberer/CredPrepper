from exams.store import checks
from exams.store.records import QuestionCheck
from exams.tests.support import StorageTestCase


class CheckStoreTests(StorageTestCase):
    def test_a_check_is_saved_and_read_back(self):
        checks.save_check(QuestionCheck(exam="dp-700", number=3, verdict="ok", confidence=0.8, sources=[{"url": "u"}]))
        found = checks.get_check("dp-700", 3)
        self.assertEqual((found.verdict, found.confidence, found.sources), ("ok", 0.8, [{"url": "u"}]))

    def test_a_missing_check_is_none(self):
        self.assertIsNone(checks.get_check("dp-700", 9))

    def test_the_checks_of_an_exam_come_by_number(self):
        for number in (5, 2):
            checks.save_check(QuestionCheck(exam="dp-700", number=number, verdict="ok"))
        checks.save_check(QuestionCheck(exam="az-104", number=1, verdict="outdated"))
        self.assertEqual([check.number for check in checks.list_checks("dp-700")], [2, 5])

    def test_deleting_an_exam_removes_its_checks_only(self):
        checks.save_check(QuestionCheck(exam="dp-700", number=1, verdict="ok"))
        checks.save_check(QuestionCheck(exam="az-104", number=1, verdict="ok"))
        checks.delete_for_exam("dp-700")
        self.assertEqual((checks.list_checks("dp-700"), len(checks.list_checks("az-104"))), ([], 1))
