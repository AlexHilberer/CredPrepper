from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.error import HTTPError

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings


class FakeResponse:
    def __init__(self, body=b"%PDF-fake", status=200, headers=None):
        self.status, self.headers, self.body = status, headers or {"Content-Type": "application/pdf", "Content-Disposition": 'attachment; filename="x.pdf"'}, BytesIO(body)

    def read(self, size):
        return self.body.read(size)


class SpaTests(TestCase):
    def test_client_side_routes_load_the_built_frontend_but_api_routes_do_not(self):
        with TemporaryDirectory() as directory:
            (Path(directory) / "index.html").write_text("<html>app</html>")
            with override_settings(FRONTEND_DIST=Path(directory)):
                page = self.client.get("/microsoft/az-104/questions")
                self.assertEqual((page.status_code, b"".join(page.streaming_content)), (200, b"<html>app</html>"))
                self.assertEqual(self.client.get("/api/nope/").status_code, 404)
                self.assertEqual(self.client.get("/uploads/missing.png").status_code, 302)

    def test_without_a_build_unknown_pages_are_404(self):
        self.assertEqual(self.client.get("/anything").status_code, 404)


@override_settings(EXPORTER_URL="http://exporter:8001")
class ExportProxyTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user("tester")

    def test_signed_out_visitors_never_reach_the_exporter(self):
        with patch("exams.export_proxy.urlopen") as upstream:
            self.assertEqual(self.client.get("/export/microsoft/az-104.pdf").status_code, 403)
        upstream.assert_not_called()

    def test_pdf_is_streamed_back_with_the_users_cookie_forwarded(self):
        self.client.force_login(self.user)
        with patch("exams.export_proxy.urlopen", return_value=FakeResponse()) as upstream:
            response = self.client.get("/export/microsoft/az-104.pdf?solutions=true&area=3")
        request = upstream.call_args.args[0]
        self.assertEqual(request.full_url, "http://exporter:8001/export/microsoft/az-104.pdf?solutions=true&area=3")
        self.assertIn("sessionid=", request.get_header("Cookie"))
        self.assertEqual((response.status_code, b"".join(response.streaming_content), response["Content-Type"]), (200, b"%PDF-fake", "application/pdf"))
        self.assertIn("x.pdf", response["Content-Disposition"])

    def test_exporter_errors_keep_their_status_and_message(self):
        self.client.force_login(self.user)
        error = HTTPError("http://exporter", 400, "bad", {"Content-Type": "application/json"}, BytesIO(b'{"detail": "No questions match these filters."}'))
        with patch("exams.export_proxy.urlopen", side_effect=error):
            response = self.client.get("/export/microsoft/az-104.pdf")
        self.assertEqual((response.status_code, b"".join(response.streaming_content)), (400, b'{"detail": "No questions match these filters."}'))

    @override_settings(EXPORTER_URL="")
    def test_without_an_exporter_the_route_does_not_exist(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get("/export/microsoft/az-104.pdf").status_code, 404)
