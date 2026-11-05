import httpx
import pytest

from app import fetch
from app.fetch import BackendError, download_images, get_json, image_urls

from .conftest import png_bytes


def test_site_images_are_found_under_the_api_prefix_and_the_legacy_one():
    texts = [
        "![a](/api/media/microsoft/az-104/images/a.png) and ![b](/api/uploads/questions/b.png)",
        '<img src="/api/media/microsoft/az-104/images/c.png">',
        "![old](/media/old/d.png)",
        "![remote](https://example.com/e.png)",
        None,
    ]
    assert image_urls(texts) == [
        "/api/media/microsoft/az-104/images/a.png",
        "/api/media/microsoft/az-104/images/c.png",
        "/api/uploads/questions/b.png",
        "/media/old/d.png",
    ]


def test_a_flaky_image_is_skipped_and_the_rest_downloaded(tmp_path):
    def handler(request):
        if request.url.path == "/media/a.png":
            raise httpx.ConnectError("boom")
        return httpx.Response(200, content=png_bytes())

    client = httpx.Client(base_url="http://backend", transport=httpx.MockTransport(handler))
    assert list(download_images(client, ["/media/a.png", "/media/b.png"], tmp_path)) == ["/media/b.png"]


def test_the_image_cap_is_logged(tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(fetch, "MAX_IMAGES", 1)
    client = httpx.Client(base_url="http://backend", transport=httpx.MockTransport(lambda request: httpx.Response(404)))
    download_images(client, ["/media/a.png", "/media/b.png"], tmp_path)
    assert "Only the first 1 of 2 images" in caplog.text


@pytest.mark.parametrize(
    "response, message",
    [
        (httpx.Response(400, json={"area": ["bad"]}), "bad"),
        (httpx.Response(400, json=["list problem"]), "list problem"),
        (httpx.Response(400, text="<html>nope</html>"), "nope"),
    ],
)
def test_a_bad_request_is_explained_whatever_the_body(response, message):
    client = httpx.Client(base_url="http://backend", transport=httpx.MockTransport(lambda request: response))
    with pytest.raises(BackendError, match=message):
        get_json(client, "/x")


def test_a_server_error_or_timeout_is_asked_again(monkeypatch):
    monkeypatch.setattr(fetch.time, "sleep", lambda seconds: None)
    answers = iter([httpx.Response(500), httpx.ConnectTimeout("slow"), httpx.Response(200, json={"ok": True})])

    def handler(request):
        answer = next(answers)
        if isinstance(answer, Exception):
            raise answer
        return answer

    client = httpx.Client(base_url="http://backend", transport=httpx.MockTransport(handler))
    assert get_json(client, "/api/exams/x/") == {"ok": True}


def test_a_server_error_that_persists_is_reported_after_the_last_attempt(monkeypatch):
    monkeypatch.setattr(fetch.time, "sleep", lambda seconds: None)
    calls = []
    client = httpx.Client(
        base_url="http://backend", transport=httpx.MockTransport(lambda request: calls.append(1) or httpx.Response(500))
    )
    with pytest.raises(httpx.HTTPStatusError):
        get_json(client, "/api/exams/x/")
    assert len(calls) == fetch.ATTEMPTS
