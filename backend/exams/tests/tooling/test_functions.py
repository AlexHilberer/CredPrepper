from azure.functions import HttpRequest, WsgiMiddleware

from config.wsgi import application
from exams.tests.support import StorageTestCase


class FunctionsAdapterTests(StorageTestCase):
    def test_the_functions_host_serves_the_api_routes(self):
        request = HttpRequest(method="GET", url="http://localhost/api/health/", headers={}, body=b"")
        response = WsgiMiddleware(application).handle(request)
        self.assertEqual((response.status_code, response.get_body()), (200, b'{"status":"ok","build":"dev"}'))

    def test_nothing_is_served_outside_the_api_prefix(self):
        for path in ["/", "/microsoft/az-104", "/media/x.png", "/uploads/x.png"]:
            self.assertEqual(self.client.get(path).status_code, 404, path)
