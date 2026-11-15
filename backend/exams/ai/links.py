"""Where the image a stored link points to lives."""

PREFIXES = (("/api/media/", "media"), ("/api/uploads/", "uploads"))
IMPORTS = "/api/imports/"


def link_location(link):
    """(container, blob name) of a link to a media, uploaded or import image, else None."""
    for prefix, container in PREFIXES:
        if link.startswith(prefix):
            return container, link.removeprefix(prefix)
    if link.startswith(IMPORTS):
        job_id, _, name = link.removeprefix(IMPORTS).partition("/images/")
        return "imports", f"{job_id}/images/{name}"
    return None
