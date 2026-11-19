import json

import httpx
import pytest
from app import weekly
from app.fetch import make_client


def run(handler):
    with make_client("token", transport=httpx.MockTransport(handler)) as client:
        return weekly.queue_all(client)


def test_every_exam_gets_its_own_request_that_rebuilds_only_the_outdated_pdfs():
    posted = []

    def handler(request):
        if request.method == "GET":
            return httpx.Response(200, json=[{"slug": "az-104"}, {"slug": "mb-330"}])
        posted.append(json.loads(request.content))
        return httpx.Response(202, json={"queued": 3})

    assert run(handler) == (6, [])
    assert posted == [{"mode": "outdated", "exam": "az-104"}, {"mode": "outdated", "exam": "mb-330"}]


def test_a_failing_exam_does_not_stop_the_others():
    def handler(request):
        if request.method == "GET":
            return httpx.Response(200, json=[{"slug": "az-104"}, {"slug": "mb-330"}])
        if json.loads(request.content)["exam"] == "az-104":
            return httpx.Response(500)
        return httpx.Response(202, json={"queued": 3})

    assert run(handler) == (3, ["az-104"])


def test_a_request_is_tried_twice():
    calls = []

    def handler(request):
        if request.method == "GET":
            return httpx.Response(200, json=[{"slug": "az-104"}])
        calls.append(1)
        return httpx.Response(502) if len(calls) == 1 else httpx.Response(202, json={"queued": 2})

    assert run(handler) == (2, [])
    assert len(calls) == 2


@pytest.mark.parametrize("status, expected", [(202, 0), (500, 1)])
def test_the_exit_status_reports_failures(monkeypatch, status, expected):
    def handler(request):
        if request.method == "GET":
            return httpx.Response(200, json=[{"slug": "az-104"}])
        return httpx.Response(status, json={"queued": 1})

    real = weekly.make_client
    monkeypatch.setenv("EXPORT_SERVICE_TOKEN", "token")
    monkeypatch.setattr(weekly, "make_client", lambda token: real(token, transport=httpx.MockTransport(handler)))
    assert weekly.main() == expected
