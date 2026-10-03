from app.fetch import image_urls


def test_site_images_are_found_under_the_api_prefix_and_the_legacy_one():
    texts = [
        "![a](/api/media/microsoft/az-104/images/a.png) and ![b](/api/uploads/questions/b.png)",
        '<img src="/api/media/microsoft/az-104/images/c.png">',
        "![old](/media/old/d.png)",
        "![remote](https://example.com/e.png)",
        None,
    ]
    assert image_urls(texts) == [
        "/api/media/microsoft/az-104/images/a.png", "/api/media/microsoft/az-104/images/c.png", "/api/uploads/questions/b.png", "/media/old/d.png",
    ]
