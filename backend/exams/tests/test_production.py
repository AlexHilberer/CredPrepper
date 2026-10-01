from pathlib import Path
from tempfile import TemporaryDirectory

from azure.functions import HttpRequest, WsgiMiddleware
from config.wsgi import application
from django.test import override_settings

from .support import StorageTestCase


class SpaTests(StorageTestCase):
    def test_functions_adapter_serves_api_routes(self):
        request = HttpRequest(method="GET", url="http://localhost/api/health/", headers={}, body=b"")
        response = WsgiMiddleware(application).handle(request)
        self.assertEqual((response.status_code, response.get_body()), (200, b'{"status":"ok"}'))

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
