from io import StringIO
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase

from exams.models import Area, Provider

FIXTURES = Path(__file__).parent / "fixtures"


class ApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("import_exams", str(FIXTURES), stdout=StringIO())
        cls.user = get_user_model().objects.create_user("tester", password="password")

    def setUp(self):
        self.client.force_login(self.user)

    def test_health(self):
        self.assertEqual(self.client.get("/api/health/").json(), {"status": "ok"})

    def test_providers_include_exam_count(self):
        self.assertEqual(self.client.get("/api/providers/").json(), [{"slug": "microsoft", "name": "Microsoft", "website_url": "", "logo_url": None, "exam_count": 1, "question_count": 3}])

    def test_provider_exams(self):
        exams = self.client.get("/api/providers/microsoft/exams/").json()
        self.assertEqual(exams, [{"slug": "demo-100", "code": "DEMO-100", "title": "Demo Exam", "question_count": 3, "is_retired": False}])

    def test_unknown_provider_returns_404(self):
        self.assertEqual(self.client.get("/api/providers/nope/exams/").status_code, 404)

    def area_id(self, name):
        return Area.objects.get(name=name).id

    def test_exam_detail_lists_areas_and_contexts_with_counts(self):
        exam = self.client.get("/api/exams/demo-100/").json()
        self.assertEqual(exam["areas"], [
            {"id": self.area_id("Compute"), "name": "Compute", "count": 1},
            {"id": self.area_id("Storage"), "name": "Storage", "count": 1},
            {"id": "none", "name": "", "count": 1},
        ])
        self.assertEqual((exam["question_count"], exam["description"], exam["official_url"]), (3, "", ""))
        self.assertEqual(exam["contexts"], [{"kind": "scenario", "count": 0}, {"kind": "case_study", "count": 2}, {"kind": "none", "count": 1}])
        self.assertEqual(exam["provider"]["slug"], "microsoft")

    def test_questions_are_paginated_with_embedded_panel(self):
        page = self.client.get("/api/exams/demo-100/questions/?page_size=2").json()
        self.assertEqual(page["count"], 3)
        self.assertEqual([question["number"] for question in page["results"]], [1, 2])
        self.assertEqual(page["results"][0]["panel"]["kind"], "case_study")
        self.assertEqual(page["results"][0]["payload"]["answers"], ["A"])
        second = self.client.get("/api/exams/demo-100/questions/?page_size=2&page=2").json()
        self.assertEqual([question["number"] for question in second["results"]], [3])

    def test_providers_are_sorted_by_name(self):
        Provider.objects.create(slug="zeta", name="Zeta")
        Provider.objects.create(slug="amazon", name="Amazon")
        names = [provider["name"] for provider in self.client.get("/api/providers/").json()]
        self.assertEqual(names, ["Amazon", "Microsoft", "Zeta"])

    def numbers(self, query):
        response = self.client.get(f"/api/exams/demo-100/questions/?{query}")
        return [question["number"] for question in response.json()["results"]]

    def test_questions_can_be_filtered_by_several_areas(self):
        storage, compute = self.area_id("Storage"), self.area_id("Compute")
        self.assertEqual(self.numbers(f"area={storage}"), [3])
        self.assertEqual(self.numbers(f"area={storage}&area={compute}"), [1, 3])
        self.assertEqual(self.numbers("area=none"), [2])

    def test_questions_include_area_name(self):
        results = self.client.get("/api/exams/demo-100/questions/").json()["results"]
        self.assertEqual([question["area"] for question in results], ["Compute", None, "Storage"])

    def test_unknown_area_is_rejected(self):
        self.assertEqual(self.client.get("/api/exams/demo-100/questions/?area=abc").status_code, 400)

    def test_questions_can_be_filtered_by_context(self):
        self.assertEqual(self.numbers("context=case_study"), [1, 2])
        self.assertEqual(self.numbers("context=none"), [3])
        self.assertEqual(self.numbers("context=scenario"), [])
        self.assertEqual(self.numbers("context=scenario&context=none"), [3])

    def test_topic_and_context_filters_combine(self):
        self.assertEqual(self.numbers(f"context=case_study&area={self.area_id('Compute')}&area={self.area_id('Storage')}"), [1])

    def test_unknown_context_is_rejected(self):
        response = self.client.get("/api/exams/demo-100/questions/?context=video")
        self.assertEqual(response.status_code, 400)

    def test_all_exams_include_provider(self):
        exams = self.client.get("/api/exams/").json()
        self.assertEqual([(exam["slug"], exam["provider"], exam["provider_name"]) for exam in exams], [("demo-100", "microsoft", "Microsoft")])

    def test_source_urls_are_not_exposed(self):
        exam = self.client.get("/api/exams/demo-100/").json()
        question = self.client.get("/api/exams/demo-100/questions/").json()["results"][0]
        self.assertNotIn("source_url", exam)
        self.assertNotIn("source_url", question)
