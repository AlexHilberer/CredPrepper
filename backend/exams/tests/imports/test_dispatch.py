import json
from unittest import mock
from urllib.error import HTTPError

from django.test import SimpleTestCase, override_settings

from exams.imports import dispatch


@override_settings(IMPORT_AGENT_URL="https://agent.example/responses")
class DispatchTests(SimpleTestCase):
    def send(self, content='{"job": "j1", "action": "process"}', status=200):
        token = mock.Mock(token="tok")
        with (
            mock.patch.object(dispatch, "credential", return_value=mock.Mock(get_token=lambda scope: token)),
            mock.patch.object(dispatch, "urlopen") as urlopen,
        ):
            urlopen.return_value.__enter__.return_value.status = status
            dispatch.send(content)
        return urlopen.call_args.args[0]

    def test_posts_the_message_as_a_background_response(self):
        request = self.send()
        body = json.loads(request.data)
        self.assertEqual(request.full_url, "https://agent.example/responses")
        self.assertEqual(request.get_header("Authorization"), "Bearer tok")
        self.assertEqual(body, {"input": '{"job": "j1", "action": "process"}', "store": True, "background": True})

    def test_a_given_url_is_used_instead_of_the_import_one(self):
        token = mock.Mock(token="tok")
        with (
            override_settings(IMPORT_AGENT_URL="https://import.example/responses"),
            mock.patch.object(dispatch, "credential", return_value=mock.Mock(get_token=lambda scope: token)),
            mock.patch.object(dispatch, "urlopen") as urlopen,
        ):
            urlopen.return_value.__enter__.return_value.status = 200
            dispatch.send("{}", "https://verify.example/responses")
        self.assertEqual(urlopen.call_args.args[0].full_url, "https://verify.example/responses")

    def test_a_refusal_raises_so_the_message_is_retried(self):
        with (
            mock.patch.object(
                dispatch, "credential", return_value=mock.Mock(get_token=lambda scope: mock.Mock(token="t"))
            ),
            mock.patch.object(dispatch, "urlopen", side_effect=HTTPError("u", 500, "boom", {}, None)),
        ):
            with self.assertRaises(HTTPError):
                dispatch.send("{}")

    @override_settings(IMPORT_AGENT_URL="")
    def test_without_an_endpoint_it_raises(self):
        with self.assertRaises(RuntimeError):
            dispatch.send("{}")
