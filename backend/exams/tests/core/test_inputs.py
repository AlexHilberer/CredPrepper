import json
from unittest.mock import patch

from django.test import SimpleTestCase

from exams.core.errors import DocumentTooLarge, UpdateConflict
from exams.core.inputs import parse_int
from exams.store import questions
from exams.study.exam import exam_mode
from exams.tests.questions.test_submissions import PAYLOADS
from exams.tests.support import StorageTestCase, json_post


class ParseIntTests(SimpleTestCase):
    def test_only_ascii_digits_are_numbers(self):
        self.assertEqual([parse_int(value) for value in ("12", "0")], [12, 0])
        for value in ("²", "١٢", "", "-1", "1.5", None, 7, ["1"], "9" * 5000):
            self.assertIsNone(parse_int(value), value)


class AllocationTests(SimpleTestCase):
    def test_huge_weights_never_allocate_more_than_the_total(self):
        counts, left = exam_mode.allocate(7, {1: 1000.0, 2: 1000.0, 3: 1e-9}, {1: 50, 2: 50, 3: 50})
        self.assertEqual((sum(counts.values()) + left), 7)


class BadInputTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.import_fixtures()
        self.admin = self.make_user("boss", "admin")
        self.login(self.admin)
        self.area = self.area_id("Compute")

    def test_login_and_profile_refuse_bodies_that_are_not_objects(self):
        self.logout()
        for body in ([], "text", 5):
            self.assertEqual(json_post(self.client, "/api/auth/login/", body).status_code, 400)
        for body in ({"username": ["a"], "password": "x"}, {"username": "boss", "password": {"a": 1}}):
            self.assertEqual(json_post(self.client, "/api/auth/login/", body).status_code, 400)
        self.login(self.admin)
        self.assertEqual(
            self.client.patch("/api/auth/profile/", json.dumps([1]), content_type="application/json").status_code, 400
        )

    def test_refresh_mode_is_validated_as_input(self):
        self.assertEqual(json_post(self.client, "/api/admin/exports/refresh/", {"mode": "bogus"}).status_code, 400)
        self.assertEqual(json_post(self.client, "/api/admin/exports/refresh/", {"mode": ["all"]}).status_code, 400)
        self.assertEqual(json_post(self.client, "/api/admin/exports/refresh/", [1]).status_code, 400)

    def test_ids_with_look_alike_digits_are_not_numbers(self):
        self.assertEqual(self.client.get("/api/questions/demo-100.²/").status_code, 404)
        self.assertEqual(self.client.get("/api/exams/demo-100/questions/?area=²").status_code, 400)
        self.assertEqual(self.client.delete("/api/flags/demo-100/²./").status_code, 404)
        self.assertEqual(
            json_post(self.client, "/api/admin/deleted/restore/", {"kind": "question", "id": "demo-100.²"}).status_code, 404
        )

    def test_unhashable_values_become_validation_errors(self):
        self.assertEqual(
            json_post(self.client, "/api/questions/demo-100.1/accept/", {"problem": ["no_area"], "accepted": True}).status_code, 400
        )
        self.assertEqual(
            json_post(self.client, "/api/exams/demo-100/questions/area/", {"number": 1, "area_id": [1]}).status_code, 400
        )
        self.assertEqual(
            json_post(self.client, 
                "/api/questions/demo-100.1/flags/", {"kind": ["retired"], "reason": "long enough reason"}
            ).status_code,
            400,
        )
        base = {"type": "multiple_choice", "area_id": self.area, "stem": "Q?"}
        bad = [
            {"choices": [{"text": "a"}, {"text": "b"}], "answers": [["A"]]},
            {"choices": [{"text": "a"}, {"text": "b"}], "answers": [{"a": 1}, "A"]},
        ]
        for payload in bad:
            self.assertEqual(
                json_post(self.client, "/api/exams/demo-100/questions/", {**base, "payload": payload}).status_code, 400, payload
            )
        slots = {
            "items": ["x", "y"],
            "slots": [{"id": ["a"], "answer": ["x"]}, {"id": {"b": 1}, "answer": {"c": 2}}],
            "template": "{{a}}",
            "templateMode": "code",
        }
        self.assertEqual(
            json_post(self.client, "/api/exams/demo-100/questions/", {**base, "type": "drag_drop", "payload": slots}).status_code,
            400,
        )
        blanks = {
            "blanks": [{"id": ["a"], "options": ["x", "y"], "answer": "x"}],
            "template": "{{a}}",
            "templateMode": "code",
        }
        self.assertEqual(
            json_post(self.client, "/api/exams/demo-100/questions/", {**base, "type": "dropdown", "payload": blanks}).status_code,
            400,
        )

    def test_a_flag_link_that_cannot_be_parsed_is_a_validation_error(self):
        response = json_post(self.client, 
            "/api/questions/demo-100.1/flags/", {"kind": "retired", "reason": "long enough reason", "link": "http://["}
        )
        self.assertEqual((response.status_code, list(response.json())), (400, ["link"]))

    def test_exam_weights_must_be_sane_numbers(self):
        for weights in (
            {str(self.area): 1e308},
            {str(self.area): float("inf")},
            {str(self.area): float("nan")},
            {str(self.area): 10_000},
        ):
            response = self.client.post(
                "/api/exams/demo-100/exam/",
                json.dumps({"count": 1, "weights": weights}),
                content_type="application/json",
            )
            self.assertEqual(response.status_code, 400, weights)

    def test_lists_and_texts_have_limits(self):
        base = {"type": "statements", "area_id": self.area, "stem": "Q?"}
        too_many = {"statements": [{"text": "s", "answer": "Yes"}] * 200}
        self.assertEqual(
            json_post(self.client, "/api/exams/demo-100/questions/", {**base, "payload": too_many}).json()["payload.statements"],
            "Use at most 30.",
        )
        long_option = {"blanks": [{"id": "a", "options": ["x" * 5000, "y"], "answer": "y"}]}
        self.assertIn(
            "payload.blanks.0.options.0",
            json_post(self.client, "/api/exams/demo-100/questions/", {**base, "type": "dropdown", "payload": long_option}).json(),
        )
        self.assertEqual(
            json_post(self.client, "/api/exams/demo-100/questions/", {**base, "payload": PAYLOADS["statements"]}).status_code, 201
        )
        self.assertEqual(
            self.client.patch(
                "/api/exams/demo-100/", json.dumps({"description": "d" * 20_000}), content_type="application/json"
            ).status_code,
            400,
        )

    def test_a_document_that_is_too_large_is_a_413(self):
        with patch("exams.catalog.views.catalog.update_exam", side_effect=DocumentTooLarge("demo-100 is too big")):
            response = self.client.patch(
                "/api/exams/demo-100/", json.dumps({"description": "short"}), content_type="application/json"
            )
        self.assertEqual(response.status_code, 413)

    def test_running_out_of_question_numbers_is_a_503(self):
        with patch(
            "exams.questions.submissions.questions.create_question", side_effect=questions.QuestionNumberTaken("taken")
        ):
            response = json_post(self.client, 
                "/api/exams/demo-100/questions/",
                {"type": "answer_reveal", "area_id": self.area, "stem": "Q?", "answer_text": "a"},
            )
        self.assertEqual(response.status_code, 503)
        self.assertIn("demo-100", response.json()["detail"])

    def test_saves_that_keep_colliding_are_a_503(self):
        with patch("exams.accounts.auth_views.user_store.update_user", side_effect=UpdateConflict("busy")):
            response = self.client.patch(
                "/api/auth/profile/", json.dumps({"display_name": "New name"}), content_type="application/json"
            )
        self.assertEqual(response.status_code, 503)
