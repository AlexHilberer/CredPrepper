from io import StringIO
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase

from exams.models import Area, Exam, Profile, Provider, Question

FIXTURES = Path(__file__).parent / "fixtures"
MC_PAYLOAD = {"choices": [{"text": "Yes"}, {"text": "No"}], "answers": ["B"]}


def make_user(username, role=Profile.Role.USER):
    user = get_user_model().objects.create_user(username, password="password")
    user.profile.role = role
    user.profile.save()
    return user


class PermissionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("import_exams", str(FIXTURES), stdout=StringIO())
        cls.exam = Exam.objects.get(slug="demo-100")
        cls.other_exam = Exam.objects.create(provider=Provider.objects.get(), slug="other", code="OTHER", title="Other")
        cls.area = Area.objects.get(exam=cls.exam, name="Compute")
        cls.user = make_user("user")
        cls.creator = make_user("creator")
        cls.maintainer = make_user("maintainer", Profile.Role.MAINTAINER)
        cls.outsider = make_user("outsider", Profile.Role.MAINTAINER)
        cls.admin = make_user("admin", Profile.Role.ADMIN)
        cls.exam.maintainers.add(cls.maintainer)
        cls.other_exam.maintainers.add(cls.outsider)
        cls.verified = Question.objects.get(exam=cls.exam, number=1)
        cls.own = Question.objects.create(exam=cls.exam, number=4, type="multiple_choice", status="Unverified", area=cls.area,
                                          stem="Mine?", payload={**MC_PAYLOAD, "choices": [{"label": "A", "text": "Yes"}, {"label": "B", "text": "No"}]}, created_by=cls.creator)

    def as_user(self, user):
        self.client.force_login(user)

    def edit(self, question, **changes):
        body = {"type": "multiple_choice", "area_id": self.area.id, "stem": "Edited?", "payload": MC_PAYLOAD, **changes}
        return self.client.patch(f"/api/questions/{question.id}/", body, content_type="application/json")

    def test_every_user_starts_with_the_user_role(self):
        self.assertEqual(get_user_model().objects.create_user("fresh").profile.role, Profile.Role.USER)

    def test_edit_permissions(self):
        cases = [
            (self.user, self.own, 403), (self.creator, self.own, 200), (self.creator, self.verified, 403),
            (self.outsider, self.verified, 403), (self.maintainer, self.verified, 200), (self.admin, self.verified, 200),
        ]
        for user, question, status in cases:
            with self.subTest(user=user.username, question=question.number):
                self.as_user(user)
                self.assertEqual(self.edit(question).status_code, status)

    def test_creator_cannot_edit_after_verification(self):
        self.as_user(self.maintainer)
        self.client.post(f"/api/questions/{self.own.id}/verify/")
        self.as_user(self.creator)
        self.assertEqual(self.edit(self.own).status_code, 403)

    def test_any_edit_sends_the_question_back_to_review(self):
        self.as_user(self.maintainer)
        response = self.edit(self.verified, stem="Better wording?")
        self.assertEqual((response.json()["status"], response.json()["stem"], response.json()["verified_by"]), ("Unverified", "Better wording?", None))
        self.verified.refresh_from_db()
        self.assertEqual((self.verified.updated_by, self.verified.status), (self.maintainer, "Unverified"))

    def test_edit_is_validated(self):
        self.as_user(self.admin)
        self.assertIn("payload.answers", self.edit(self.verified, payload={"choices": MC_PAYLOAD["choices"], "answers": []}).json())

    def test_verify_records_who_verified(self):
        for user, status in [(self.creator, 403), (self.outsider, 403), (self.maintainer, 200)]:
            with self.subTest(user=user.username):
                self.as_user(user)
                self.assertEqual(self.client.post(f"/api/questions/{self.own.id}/verify/").status_code, status)
        self.own.refresh_from_db()
        self.assertEqual((self.own.status, self.own.verified_by), ("Verified", self.maintainer))
        self.assertIsNotNone(self.own.verified_at)

    def test_delete_permissions(self):
        for user, status in [(self.creator, 403), (self.outsider, 403), (self.maintainer, 204)]:
            with self.subTest(user=user.username):
                self.as_user(user)
                self.assertEqual(self.client.delete(f"/api/questions/{self.own.id}/").status_code, status)
        self.assertFalse(Question.objects.filter(pk=self.own.pk).exists())

    def test_question_flags_follow_the_rules(self):
        self.as_user(self.creator)
        results = {q["number"]: q for q in self.client.get("/api/exams/demo-100/questions/").json()["results"]}
        self.assertEqual([results[4][flag] for flag in ("can_edit", "can_delete", "can_verify")], [True, False, False])
        self.assertEqual((results[1]["can_edit"], results[4]["created_by"]), (False, "creator"))
        self.as_user(self.maintainer)
        flags = self.client.get(f"/api/questions/{self.verified.id}/").json()
        self.assertEqual([flags[flag] for flag in ("can_edit", "can_delete", "can_verify")], [True, True, True])

    def test_exam_details_can_be_edited_by_maintainers_only(self):
        body = {"description": "New **text**", "official_url": "https://learn.microsoft.com/exam"}
        for user, status in [(self.user, 403), (self.outsider, 403), (self.maintainer, 200)]:
            with self.subTest(user=user.username):
                self.as_user(user)
                self.assertEqual(self.client.patch("/api/exams/demo-100/", body, content_type="application/json").status_code, status)
        self.exam.refresh_from_db()
        self.assertEqual((self.exam.description, self.exam.official_url), (body["description"], body["official_url"]))
        self.assertTrue(self.client.get("/api/exams/demo-100/").json()["can_maintain"])
        bad_url = self.client.patch("/api/exams/demo-100/", {"official_url": "not a url"}, content_type="application/json")
        self.assertEqual(bad_url.status_code, 400)

    def test_review_queue_shows_unverified_questions_of_maintained_exams(self):
        Question.objects.create(exam=self.other_exam, number=1, type="answer_reveal", status="Unverified", stem="Other?", answer_text="x")
        self.as_user(self.user)
        self.assertEqual(self.client.get("/api/review/").status_code, 403)
        self.as_user(self.maintainer)
        review = self.client.get("/api/review/").json()
        self.assertEqual([(q["exam_slug"], q["number"]) for q in review["results"]], [("demo-100", 4)])
        self.assertEqual(review["exams"], [{"slug": "demo-100", "code": "DEMO-100", "count": 1}])
        self.as_user(self.admin)
        self.assertEqual(self.client.get("/api/review/").json()["count"], 2)
        self.assertEqual(self.client.get("/api/review/?exam=other").json()["count"], 1)

    def test_me_reports_role_and_maintained_exams(self):
        self.as_user(self.maintainer)
        me = self.client.get("/api/auth/me/").json()
        self.assertEqual((me["username"], me["role"], me["is_admin"], me["maintained_exams"]), ("maintainer", "maintainer", False, ["demo-100"]))
        superuser = get_user_model().objects.create_superuser("root", password="password")
        self.as_user(superuser)
        self.assertTrue(self.client.get("/api/auth/me/").json()["is_admin"])
