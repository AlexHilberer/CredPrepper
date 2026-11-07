"""Names of the blobs a PDF import keeps in the imports container."""


def page_blob(job_id, page, extension):
    return f"{job_id}/pages/p{page:04d}.{extension}"


def window_blob(job_id, first, last):
    return f"{job_id}/windows/{first:04d}-{last:04d}.json"


def wide_blob(job_id, image_name):
    """Where the record of a figure's wider picture is kept (which picture it was cut from, and where)."""
    return f"{job_id}/wide/{image_name}.json"
