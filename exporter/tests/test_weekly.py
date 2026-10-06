import json

import httpx

from app.fetch import make_client
from app.weekly import queue_all


def test_every_exam_gets_its_own_rebuild_request():
    posted = []

    def handler(request):
        if request.method == "GET":
            return httpx.Response(200, json=[{"slug": "az-104"}, {"slug": "mb-330"}])
        posted.append(json.loads(request.content))
        return httpx.Response(202, json={"queued": 3})

    with make_client("token", transport=httpx.MockTransport(handler)) as client:
        assert queue_all(client) == 6
    assert posted == [{"mode": "all", "exam": "az-104"}, {"mode": "all", "exam": "mb-330"}]
