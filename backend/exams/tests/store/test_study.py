from exams.store import study
from exams.store.records import Study
from exams.tests.support import StorageTestCase


def mark(number):
    def change(saved):
        saved.questions[str(number)] = {"box": 2}
        saved.marked = sorted({*saved.marked, number})
        saved.tags.setdefault("hard", []).append(number)

    return change


class StudyStoreTests(StorageTestCase):
    def test_a_missing_record_is_empty(self):
        saved = study.get_study("u1", "az-900")
        self.assertEqual(
            (saved.user, saved.exam, saved.questions, saved.tags, saved.marked), ("u1", "az-900", {}, {}, [])
        )

    def test_changes_are_stored_and_other_questions_are_kept(self):
        study.modify_study("u1", "az-900", mark(1))
        study.modify_study("u1", "az-900", mark(2))
        saved = study.get_study("u1", "az-900")
        self.assertEqual(sorted(saved.questions), ["1", "2"])
        self.assertEqual((saved.marked, saved.tags), ([1, 2], {"hard": [1, 2]}))
        self.assertTrue(saved.updated_at)

    def test_each_person_and_exam_has_their_own_record(self):
        study.modify_study("u1", "az-900", mark(1))
        self.assertEqual(study.get_study("u2", "az-900").questions, {})
        self.assertEqual(study.get_study("u1", "az-104").questions, {})

    def test_forgetting_a_question_removes_its_results_tag_and_mark_for_everybody(self):
        for user in ("u1", "u2"):
            study.modify_study(user, "az-900", mark(1))
            study.modify_study(user, "az-900", mark(2))
        study.modify_study("u3", "az-104", mark(1))
        study.forget_question("az-900", 1)
        for user in ("u1", "u2"):
            saved = study.get_study(user, "az-900")
            self.assertEqual((list(saved.questions), saved.marked, saved.tags), (["2"], [2], {"hard": [2]}))
        study.forget_question("az-900", 2)
        self.assertEqual(study.get_study("u1", "az-900").tags, {})
        self.assertEqual(list(study.get_study("u3", "az-104").questions), ["1"])

    def test_deleting_an_exam_deletes_every_persons_record_of_it(self):
        study.modify_study("u1", "az-900", mark(1))
        study.modify_study("u2", "az-900", mark(1))
        study.modify_study("u1", "az-104", mark(1))
        study.delete_for_exam("az-900")
        self.assertEqual(study.get_study("u1", "az-900"), Study(user="u1", exam="az-900"))
        self.assertEqual(study.get_study("u2", "az-900"), Study(user="u2", exam="az-900"))
        self.assertEqual(list(study.get_study("u1", "az-104").questions), ["1"])
