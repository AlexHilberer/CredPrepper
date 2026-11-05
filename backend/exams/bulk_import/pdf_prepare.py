"""Reads a PDF with poppler: page count, text layer per page, page renders and the plan of overlapping windows."""

import os
import re
import subprocess

from config.system_config import setting

TIMEOUT = setting("pdf", "tool_timeout_seconds")
RENDER_WIDTH = setting("pdf", "render_width")
WINDOW_PAGES = setting("pdf", "window_pages")
WINDOW_OVERLAP = setting("pdf", "window_overlap")
MAX_PAGES = setting("pdf", "max_pages")
MAX_ASPECT = setting("pdf", "max_page_aspect")
MAX_PAGE_AREA = setting("pdf", "max_page_area")


class PdfError(Exception):
    pass


def tool(args, **options):
    """Run a poppler tool with a bare environment; raises PdfError with its message."""
    try:
        result = subprocess.run(
            args,
            capture_output=True,
            timeout=options.pop("timeout", TIMEOUT),
            env={"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "LANG": "C.UTF-8"},
            **options,
        )
    except subprocess.TimeoutExpired as error:
        raise PdfError("Reading the PDF took too long.") from error
    except FileNotFoundError as error:
        raise PdfError("The PDF tools are not installed.") from error
    if result.returncode != 0:
        raise PdfError(result.stderr.decode(errors="replace").strip()[:300] or "The PDF could not be read.")
    return result.stdout


def page_count(path):
    info = tool(["pdfinfo", path]).decode(errors="replace")
    if re.search(r"^Encrypted:\s+yes", info, re.M):
        raise PdfError("The PDF is encrypted; remove the password and upload it again.")
    found = re.search(r"^Pages:\s+(\d+)", info, re.M)
    if not found or int(found.group(1)) < 1:
        raise PdfError("The PDF has no pages.")
    pages = int(found.group(1))
    if pages > MAX_PAGES:
        raise PdfError(f"The PDF has {pages} pages; the limit is {MAX_PAGES}.")
    check_page_sizes(path, pages)
    return pages


def check_page_sizes(path, pages):
    """Refuses pages so large or so elongated that rendering them to 1400 px wide would exhaust memory."""
    sizes = re.findall(
        r"^Page\s+\d+ size:\s+([\d.]+) x ([\d.]+)",
        tool(["pdfinfo", "-f", "1", "-l", str(pages), path]).decode(errors="replace"),
        re.M,
    )
    for width, height in ((float(w), float(h)) for w, h in sizes):
        if (
            min(width, height) < 1
            or max(width, height) / min(width, height) > MAX_ASPECT
            or width * height > MAX_PAGE_AREA
        ):
            raise PdfError("The PDF has a page with an unusual size and cannot be read.")


def page_text(path, page):
    return tool(["pdftotext", "-layout", "-f", str(page), "-l", str(page), path, "-"]).decode(errors="replace")


def render_page(path, page, directory, width=RENDER_WIDTH):
    """The JPEG of one page, scaled to `width` pixels wide; returns its path."""
    prefix = os.path.join(directory, f"page{page}")
    tool(
        [
            "pdftoppm",
            "-f",
            str(page),
            "-l",
            str(page),
            "-scale-to-x",
            str(width),
            "-scale-to-y",
            "-1",
            "-jpeg",
            "-jpegopt",
            "quality=80",
            "-singlefile",
            path,
            prefix,
        ]
    )
    return f"{prefix}.jpg"


def plan_windows(pages, size=WINDOW_PAGES, overlap=WINDOW_OVERLAP):
    """[(first, last)] windows covering 1..pages, each starting `overlap` pages before the previous one ended."""
    windows, first = [], 1
    while True:
        last = min(first + size - 1, pages)
        windows.append((first, last))
        if last >= pages:
            return windows
        first = last - overlap + 1
