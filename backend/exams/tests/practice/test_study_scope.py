from django.test import SimpleTestCase

from exams.questions import scope
from exams.store.records import Study
from exams.tests.support import StorageTestCase


def study_with(**fields):
    return Study(user="u", exam="demo", **fields)


ROWS = [{"number": number} for number in range(1, 6)]


def numbers(rows):
    return [row["number"] for row in rows]


class NarrowTests(SimpleTestCase):
    def test_no_filter_keeps_everything(self):
        self.assertEqual(numbers(scope.narrow(ROWS, study_with())), [1, 2, 3, 4, 5])

    def test_tags_match_any_of_them_ignoring_case(self):
        saved = study_with(tags={"Net": [1, 2], "vm": [2, 3]})
        self.assertEqual(numbers(scope.narrow(ROWS, saved, tags=["net"])), [1, 2])
        self.assertEqual(numbers(scope.narrow(ROWS, saved, tags=["NET", "vm"])), [1, 2, 3])
        self.assertEqual(numbers(scope.narrow(ROWS, saved, tags=["other"])), [])

    def test_marked_and_not_marked(self):
        saved = study_with(marked=[2, 4])
        self.assertEqual(numbers(scope.narrow(ROWS, saved, marked=["1"])), [2, 4])
        self.assertEqual(numbers(scope.narrow(ROWS, saved, marked=["0"])), [1, 3, 5])
        self.assertEqual(numbers(scope.narrow(ROWS, saved, marked=["1", "0"])), [1, 2, 3, 4, 5])

    def test_memory_groups(self):
        saved = study_with(questions={"2": {"box": 2}, "3": {"box": 3}, "4": {"box": 5}})
        pick = lambda *names: numbers(scope.narrow(ROWS, saved, memory=names))
        self.assertEqual((pick("new"), pick("poor"), pick("medium"), pick("good")), ([1, 5], [2], [3], [4]))
        self.assertEqual(pick("poor", "good"), [2, 4])

    def test_filters_combine(self):
        saved = study_with(tags={"a": [1, 2, 3]}, marked=[2, 3], questions={"3": {"box": 1}})
        self.assertEqual(numbers(scope.narrow(ROWS, saved, tags=["a"], marked=["1"], memory=["poor"])), [3])


class ScopeApiTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.import_fixtures()
        for number in range(4, 13):
            self.add_question("demo-100", number)
        self.login(self.make_user("tester"))
        self.send("put", "/api/exams/demo-100/study/tags/", {"number": 1, "tags": ["Net"], "marked": True})
        self.send("put", "/api/exams/demo-100/study/tags/", {"number": 2, "tags": ["net", "vm"]})
        self.send(
            "post",
            "/api/exams/demo-100/study/results/",
            {
                "mode": "cards",
                "results": [{"number": 3, "correct": 0, "total": 1}, {"number": 1, "correct": 1, "total": 1}],
            },
        )

    def send(self, method, url, data=None):
        return getattr(self.client, method)(url, data or {}, content_type="application/json")

    def listed(self, query):
        response = self.client.get(f"/api/exams/demo-100/questions/?page_size=50&{query}")
        self.assertEqual(response.status_code, 200, response.content)
        return sorted(item["number"] for item in response.json()["results"])

    def test_the_list_follows_tags_marks_and_memory(self):
        self.assertEqual(self.listed("tag=net"), [1, 2])
        self.assertEqual(self.listed("tag=vm"), [2])
        self.assertEqual(self.listed("marked=1"), [1])
        self.assertEqual(self.listed("memory=poor"), [1, 3])
        self.assertEqual(self.listed("memory=new&tag=net"), [2])
        self.assertEqual(len(self.listed("marked=0")), 11)

    def test_bad_values_are_refused(self):
        self.assertEqual(self.client.get("/api/exams/demo-100/questions/?memory=great").status_code, 400)
        self.assertEqual(self.client.get("/api/exams/demo-100/questions/?marked=yes").status_code, 400)

    def test_another_person_sees_their_own_scope(self):
        self.login(self.make_user("other"))
        self.assertEqual(self.listed("tag=net"), [])

    def test_an_exam_draws_only_from_the_scope(self):
        response = self.send("post", "/api/exams/demo-100/exam/", {"count": 2, "scope": {"tag": ["net"]}})
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(sorted(item["number"] for item in response.json()["questions"]), [1, 2])

    def test_an_exam_cannot_ask_for_more_than_the_scope_holds_or_an_empty_scope(self):
        self.assertEqual(
            self.send("post", "/api/exams/demo-100/exam/", {"count": 3, "scope": {"tag": ["net"]}}).status_code, 400
        )
        self.assertEqual(
            self.send("post", "/api/exams/demo-100/exam/", {"count": 1, "scope": {"tag": ["none"]}}).status_code, 400
        )
        self.assertEqual(self.send("post", "/api/exams/demo-100/exam/", {"count": 1, "scope": [1]}).status_code, 400)
