from django.test import override_settings

from exams import embeddings
from exams.bulk_import import duplicates
from exams.store import questions

from .support import StorageTestCase

BLOB = "Which Azure service stores unstructured data such as images and backups in the cloud"
SETS = "How many virtual machines can be placed inside one availability set at most"
KEYS = "Which feature rotates the encryption keys of a storage account automatically each year"
PAYLOAD = {"choices": [{"label": "A", "text": "Blob storage"}, {"label": "B", "text": "Queue storage"}], "answers": ["A"]}


def draft(stem):
    return {"type": "multiple_choice", "stem": stem, "answer_text": "", "payload": PAYLOAD}


@override_settings(FOUNDRY_ENDPOINT="fake")
class ClosestTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.add_exam("demo", areas=["One"])
        for number, stem in enumerate([BLOB, SETS, KEYS], 1):
            self.add_question("demo", number, type="multiple_choice", stem=stem, payload=PAYLOAD)
            embeddings.refresh_question(questions.get_question("demo", number))

    def test_the_closest_question_comes_first_with_its_score(self):
        (matches,) = duplicates.closest("demo", [draft(BLOB + " today")])
        self.assertEqual([match["number"] for match in matches][0], 1)
        self.assertEqual(len(matches), 3)
        self.assertEqual(matches, sorted(matches, key=lambda match: -match["score"]))
        self.assertGreater(matches[0]["score"], 0.8)

    def test_each_draft_gets_its_own_matches_and_short_stems_get_none(self):
        found = duplicates.closest("demo", [draft(SETS), draft("too short"), draft(KEYS)])
        self.assertEqual([found[0][0]["number"], found[1], found[2][0]["number"]], [2, [], 3])

    def test_case_study_text_in_front_of_the_question_does_not_hide_a_duplicate(self):
        background = "\n\n".join(["Contoso is an online retail company that wants to modernize its analytics platform and uses many sources, teams and requirements."] * 8)
        (plain,) = duplicates.closest("demo", [draft(BLOB)])
        first, second = BLOB[:45], BLOB[45:]
        (padded,) = duplicates.closest("demo", [draft(background + "\n\n" + first + "\n\n" + second)])
        self.assertEqual(padded[0]["number"], 1)
        self.assertGreater(padded[0]["score"], 0.85)
        self.assertGreater(plain[0]["score"], 0.99)

    def test_a_short_stem_has_no_tail(self):
        self.assertIsNone(duplicates.tail_of("a short stem"))
        self.assertIsNone(duplicates.tail_of("long text " * 100))  # one paragraph: nothing to cut
        stem = "\n\n".join(["background paragraph with many words in it " * 6] * 3 + ["You need to do the first thing.", "What should you do?"])
        self.assertEqual(duplicates.tail_of(stem), "you need to do the first thing what should you do")
        self.assertEqual(duplicates.tail_of(stem + "\n\nNOTE: Each correct selection is worth one point."), "you need to do the first thing what should you do")

    def test_a_deleted_question_is_not_a_match(self):
        self.change_question("demo", 1, deleted_at="2026-01-01T00:00:00+00:00")
        (matches,) = duplicates.closest("demo", [draft(BLOB)])
        self.assertNotIn(1, [match["number"] for match in matches])

    def test_an_exam_without_vectors_has_no_matches(self):
        self.add_exam("empty")
        self.assertEqual(duplicates.closest("empty", [draft(BLOB)]), [[]])

    @override_settings(FOUNDRY_ENDPOINT="")
    def test_it_returns_none_when_duplicate_detection_is_off(self):
        self.assertIsNone(duplicates.closest("demo", [draft(BLOB)]))
