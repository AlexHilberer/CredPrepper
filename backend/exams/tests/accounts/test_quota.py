import json
from datetime import datetime, timezone
from unittest import mock

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings

from exams.accounts import quota
from exams.ai import llm
from exams.exports import variants as exports
from exams.store import catalog
from exams.store.clients import table
from exams.tests.assistants.test_question_helper import answer
from exams.tests.support import StorageTestCase, example_zip, json_post

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32


def limited(kind):
    return mock.patch.dict(quota.LIMITS, {kind: 1})


class ConsumeTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.make_user("ann"), self.make_user("bob")

    def test_counts_per_person_kind_and_day(self):
        with limited("uploads"):
            quota.consume(self.ann, "uploads")
            quota.consume(self.bob, "uploads")
            with self.assertRaises(quota.Throttled):
                quota.consume(self.ann, "uploads")
            with mock.patch.object(quota, "utc_now", return_value=datetime(2030, 1, 2, tzinfo=timezone.utc)):
                quota.consume(self.ann, "uploads")

    def test_a_new_day_deletes_the_persons_rows_older_than_two_days(self):
        def days(user):
            return sorted(row["RowKey"] for row in table("quotas").query_entities(f"PartitionKey eq '{user.id}'"))

        def on(day):
            return mock.patch.object(quota, "utc_now", return_value=datetime(2030, 1, day, tzinfo=timezone.utc))

        for user in (self.ann, self.bob):
            for day in (1, 2, 3):
                with on(day):
                    quota.consume(user, "uploads")
        with on(5):
            quota.consume(self.ann, "uploads")
        self.assertEqual(days(self.ann), ["2030-01-03:uploads", "2030-01-05:uploads"])
        self.assertEqual(len(days(self.bob)), 3)

    def test_a_failed_cleanup_never_fails_the_request(self):
        with mock.patch.object(quota.quotas, "prune", side_effect=RuntimeError("down")):
            quota.consume(self.ann, "uploads")

    def test_the_message_names_the_thing_and_the_limit(self):
        with limited("uploads"):
            quota.consume(self.ann, "uploads")
            with self.assertRaises(quota.Throttled) as caught:
                quota.consume(self.ann, "uploads")
        self.assertEqual(caught.exception.status_code, 429)
        self.assertEqual(
            str(caught.exception.detail), "Daily limit for picture uploads reached (1). It resets at midnight UTC."
        )

    def test_admins_are_exempt_and_maintainers_count_like_users(self):
        boss, keeper = self.make_user("boss", "admin"), self.make_user("keeper", "maintainer")
        with limited("uploads"):
            for _ in range(3):
                quota.consume(boss, "uploads")
            quota.consume(keeper, "uploads")
            with self.assertRaises(quota.Throttled):
                quota.consume(keeper, "uploads")


class GuardedEndpointTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.ann = self.make_user("ann")
        self.login(self.ann)

    def assert_second_call_is_refused(self, call, thing):
        self.assertLess(call().status_code, 400)
        response = call()
        self.assertEqual(response.status_code, 429)
        self.assertIn(f"Daily limit for {thing} reached (1)", response.json()["detail"])

    @override_settings(FOUNDRY_ENDPOINT="fake")
    def test_helper_turns(self):
        self.add_exam("quiz-1", areas=("Compute",))

        def call():
            with mock.patch.object(llm, "FAKE_HANDLER", lambda *args: answer("ok")):
                return self.client.post(
                    "/api/exams/quiz-1/helper/turn/", {"message": "hi"}, content_type="application/json"
                )

        with limited("helper_turns"):
            first = call()
            self.assertNotEqual(first.status_code, 429)
            self.assertEqual(call().status_code, 429)

    def test_uploads(self):
        with limited("uploads"):
            self.assert_second_call_is_refused(
                lambda: self.client.post("/api/uploads/", {"image": SimpleUploadedFile("a.png", PNG)}),
                "picture uploads",
            )

    def test_submissions(self):
        self.import_fixtures()
        body = {"type": "answer_reveal", "area_id": self.area_id("Compute"), "stem": "What?",
                "explanation": "", "answer_text": "Because", "payload": {}}

        def call():
            return self.client.post("/api/exams/demo-100/questions/", body, content_type="application/json")

        with limited("submissions"):
            self.assert_second_call_is_refused(call, "question submissions")

    def test_import_starts(self):
        self.add_exam("dp-700", areas=("A",))
        jobs = [
            self.client.post("/api/imports/", {"file": SimpleUploadedFile("d.zip", example_zip())}).json()["id"]
            for _ in range(2)
        ]
        calls = iter(jobs)
        with limited("import_starts"):
            self.assert_second_call_is_refused(
                lambda: json_post(self.client, f"/api/imports/{next(calls)}/start/", {"exam": "dp-700"}),
                "import starts",
            )

    def test_unverified_pdf_builds(self):
        self.import_fixtures()
        variant = exports.variants_for(catalog.get_exam("demo-100"), True)[0]
        key = exports.key_of(exports.normalize(variant["options"]))
        with limited("export_builds"):
            self.assert_second_call_is_refused(
                lambda: json_post(self.client, "/api/exams/demo-100/exports/", {"key": key}), "PDF builds"
            )

    def test_voice_turns_are_admin_only_so_the_limit_never_applies_to_admins(self):
        self.as_user(self.make_user("boss", "admin"))
        with limited("voice_turns"):
            for _ in range(2):
                response = json_post(self.client, "/api/voice/turn/", {"exam": "nope"})
                self.assertNotEqual(response.status_code, 429)
