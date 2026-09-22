import random
import re
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import Response

from .compile import CompileError, compile_pdf
from .fetch import BackendError, download_images, fetch_exam, fetch_questions, image_urls, make_client
from .model import build_models
from .render import render_document

app = FastAPI(title="Exam exporter")


def get_transport():
    """Replaced in tests with an httpx mock transport."""
    return None


@app.get("/export/health")
def health():
    return {"status": "ok"}


def backend_filters(unverified, area, context, question_type):
    filters = [] if unverified else [("verified_only", "1")]
    return filters + [("area", value) for value in area] + [("context", value) for value in context] + [("type", value) for value in question_type]


def texts_with_images(questions, solutions):
    for question in questions:
        yield question["stem"]
        if solutions:
            yield question["answer_text"]
            yield question["explanation"]
        yield from (choice["text"] for choice in question["payload"]["choices"])
        yield from (statement["text"] for statement in question["payload"]["statements"])
        if question["panel"]:
            yield question["panel"]["html"] or question["panel"]["markdown"]


@app.get("/export/{provider}/{exam}.pdf")
def export_pdf(
    request: Request,
    provider: str,
    exam: str,
    solutions: bool = False,
    explanations: bool = True,
    unverified: bool = False,
    area: list[str] = Query(default=[]),
    context: list[Literal["case_study", "scenario", "none"]] = Query(default=[]),
    type: list[Literal["multiple_choice", "dropdown", "drag_drop", "statements", "answer_reveal"]] = Query(default=[]),
    order: Literal["area", "random"] = "area",
    case_studies: Literal["appendix", "inline"] = "appendix",
    scenarios: Literal["appendix", "inline"] = "inline",
    seed: int | None = None,
    transport=Depends(get_transport),
):
    options = {
        "solutions": solutions, "explanations": solutions and explanations, "unverified": unverified, "area": area,
        "context": context, "type": type, "order": order, "placements": {"case_study": case_studies, "scenario": scenarios}, "seed": seed if seed is not None else random.randrange(1, 10**6),
    }
    try:
        with make_client(request.headers.get("cookie", ""), transport) as client, TemporaryDirectory() as directory:
            workdir = Path(directory)
            exam_data = fetch_exam(client, provider, exam)
            questions = fetch_questions(client, exam, backend_filters(unverified, area, context, type))
            if not questions:
                raise HTTPException(400, "No questions match these filters.")
            logo_url = exam_data["provider"].get("logo_url")
            images = download_images(client, image_urls(texts_with_images(questions, solutions)) + ([logo_url] if logo_url else []), workdir)
            models, panels = build_models(questions, images, solutions)
            latex = render_document(exam_data, questions, models, panels, options, images.get(logo_url))
            pdf = compile_pdf(latex, workdir)
    except BackendError as error:
        raise HTTPException(error.status, str(error)) from error
    except CompileError as error:
        raise HTTPException(500, str(error)) from error
    filename = f"{re.sub(r'[^A-Za-z0-9-]+', '-', exam_data['code'])}_questions_{date.today().isoformat()}.pdf"
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{filename}"'})
