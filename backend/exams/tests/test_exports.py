import json

from rest_framework.exceptions import ValidationError

from exams import exports
from exams.store import catalog, exports as export_store, files
from exams.store.clients import queue
from exams.store.records import ExportRecord, now_iso

from .support import StorageTestCase

TOKEN = "worker-secret-token"


def queued_messages():
    return [json.loads(message.content) for message in queue("export-requests").receive_messages(max_messages=32, visibility_timeout=1)]


class ExportOptionTests(StorageTestCase):
    def test_options_are_completed_and_normalised(self):
        options = exports.normalize({"solutions": False, "explanations": True, "type": ["dropdown", "drag_drop", "dropdown"]})
        self.assertEqual((options["explanations"], options["type"], options["order"], options["case_studies"], options["scenarios"]), (False, ["drag_drop", "dropdown"], "area", "appendix", "inline"))

    def test_invalid_options_are_reported_per_option(self):
        with self.assertRaises(ValidationError) as caught:
            exports.normalize({"order": "chaos", "type": ["essay"], "area": ["9"], "solutions": "yes", "context": ["video"]}, area_ids=[1, 2])
        self.assertEqual(set(caught.exception.detail), {"order", "type", "area", "solutions", "context"})

    def test_equivalent_requests_share_one_key(self):
        first = exports.normalize({"area": ["2", "1"]}, area_ids=[1, 2])
        second = exports.normalize({"area": ["1", "2", "1"], "explanations": True}, area_ids=[1, 2])
        self.assertEqual(exports.key_of(first), exports.key_of(second))
        self.assertNotEqual(exports.key_of(first), exports.key_of(exports.normalize({"solutions": True})))


class ExportApiTests(StorageTestCase):
    extra_settings = {"EXPORT_SERVICE_TOKEN": TOKEN}

    def setUp(self):
        super().setUp()
        self.import_fixtures()
        self.user = self.make_user("tester")
        self.admin = self.make_user("boss", "admin")
        self.login(self.user)

    def mark_ready(self, key, options, version=None, content=b"%PDF-1.7 fake"):
        exam = catalog.get_exam("demo-100")
        export_store.save_export(ExportRecord(exam="demo-100", key=key, options=options, status="ready", source_version=version or exam.version, generated_at=now_iso(), size=len(content)))
        files.put("exports", export_store.pdf_name("microsoft", "demo-100", key), content, "application/pdf")

    def standard_keys(self):
        return {variant["id"]: exports.key_of(exports.normalize(variant["options"])) for variant in exports.STANDARD_VARIANTS}

    def test_standard_variants_start_missing_and_not_refreshable_by_users(self):
        body = self.client.get("/api/exams/demo-100/exports/").json()
        self.assertEqual([(variant["id"], variant["state"], variant["url"]) for variant in body["variants"]], [("questions", "missing", None), ("solutions", "missing", None), ("explained", "missing", None)])
        self.assertFalse(body["can_refresh"])

    def test_a_ready_export_is_listed_with_its_download_url_and_served(self):
        key = self.standard_keys()["questions"]
        self.mark_ready(key, exports.normalize({}))
        variant = self.client.get("/api/exams/demo-100/exports/").json()["variants"][0]
        self.assertEqual((variant["state"], variant["url"]), ("ready", f"/api/exports/microsoft/demo-100/{key}.pdf"))
        response = self.client.get(variant["url"])
        self.assertEqual((b"".join(response.streaming_content), response["Content-Type"]), (b"%PDF-1.7 fake", "application/pdf"))
        self.assertRegex(response["Content-Disposition"], r'^attachment; filename="DEMO-100_questions_\d{4}-\d{2}-\d{2}\.pdf"$')
        self.assertEqual(self.client.get("/api/exports/microsoft/demo-100/0000000000000000.pdf").status_code, 404)
        self.logout()
        self.assertEqual(self.client.get(variant["url"]).status_code, 302)

    def test_changed_content_makes_a_ready_export_outdated_but_still_downloadable(self):
        key = self.standard_keys()["questions"]
        self.mark_ready(key, exports.normalize({}))
        self.change_question("demo-100", 1, stem="Reworded?")
        variant = self.client.get("/api/exams/demo-100/exports/").json()["variants"][0]
        self.assertEqual((variant["state"], bool(variant["url"])), ("outdated", True))

    def test_a_custom_export_is_queued_once_and_reports_building(self):
        body = {"options": {"solutions": True, "type": ["statements"], "area": [str(self.area_id("Compute"))]}}
        first = self.client.post("/api/exams/demo-100/exports/", body, content_type="application/json")
        self.assertEqual((first.status_code, first.json()["state"]), (202, "building"))
        self.client.post("/api/exams/demo-100/exports/", body, content_type="application/json")
        messages = queued_messages()
        self.assertEqual(len(messages), 1)
        self.assertEqual((messages[0]["exam"], messages[0]["provider"], messages[0]["options"]["type"]), ("demo-100", "microsoft", ["statements"]))
        status = self.client.get(f"/api/exams/demo-100/exports/{first.json()['key']}/").json()
        self.assertEqual((status["state"], status["url"]), ("building", None))

    def test_invalid_custom_options_are_rejected(self):
        response = self.client.post("/api/exams/demo-100/exports/", {"options": {"order": "chaos", "area": ["99"]}}, content_type="application/json")
        self.assertEqual((response.status_code, set(response.json())), (400, {"order", "area"}))
        self.assertEqual(queued_messages(), [])

    def test_only_admins_can_refresh_and_a_refresh_queues_every_standard_variant(self):
        self.assertEqual(self.client.post("/api/exams/demo-100/exports/refresh/").status_code, 403)
        self.login(self.admin)
        self.mark_ready(self.standard_keys()["questions"], exports.normalize({}))
        response = self.client.post("/api/exams/demo-100/exports/refresh/")
        self.assertEqual(response.status_code, 202)
        self.assertEqual(len(queued_messages()), 3)
        self.assertTrue(self.client.get("/api/exams/demo-100/exports/").json()["can_refresh"])

    def test_admin_overview_and_outdated_refresh(self):
        self.login(self.admin)
        key = self.standard_keys()["questions"]
        self.mark_ready(key, exports.normalize({}))
        overview = self.client.get("/api/admin/exports/").json()
        self.assertEqual([(variant["id"], variant["state"]) for variant in overview[0]["variants"]], [("questions", "ready"), ("solutions", "missing"), ("explained", "missing")])
        queued = self.client.post("/api/admin/exports/refresh/", {"mode": "outdated"}, content_type="application/json").json()["queued"]
        self.assertEqual(queued, 2)
        again = self.client.post("/api/admin/exports/refresh/", {"mode": "outdated"}, content_type="application/json").json()["queued"]
        self.assertEqual(again, 0)

    def test_service_token_reads_everything_and_may_only_request_outdated_exports(self):
        self.logout()
        headers = {"HTTP_AUTHORIZATION": f"Bearer {TOKEN}"}
        self.assertEqual(self.client.get("/api/exams/demo-100/", **headers).status_code, 200)
        self.assertEqual(self.client.get("/api/admin/exports/", **headers).status_code, 200)
        self.assertEqual(self.client.post("/api/admin/exports/refresh/", {"mode": "outdated"}, content_type="application/json", **headers).status_code, 202)
        for method, url in [("patch", "/api/exams/demo-100/"), ("delete", "/api/exams/demo-100/"), ("post", "/api/exams/demo-100/exports/refresh/")]:
            self.assertEqual(getattr(self.client, method)(url, {}, content_type="application/json", **headers).status_code, 403, url)
        self.assertEqual(self.client.get("/api/exams/demo-100/", HTTP_AUTHORIZATION="Bearer wrong").status_code, 403)
        self.assertEqual(self.client.get("/api/exams/demo-100/").status_code, 403)

    def test_deleting_an_exam_removes_its_exports(self):
        key = self.standard_keys()["questions"]
        self.mark_ready(key, exports.normalize({}))
        catalog.delete_exam("demo-100")
        self.assertIsNone(files.size_of("exports", export_store.pdf_name("microsoft", "demo-100", key)))
        self.assertEqual(export_store.list_exports("demo-100"), [])
