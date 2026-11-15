import asyncio

from common.host import django_boot, serve
from opentelemetry import trace
from pydantic import BaseModel

django_boot()

from exams.management.commands.process_imports import handle_content  # noqa: E402

WORKFLOW_NAME = "import-v1"


class ImportRequest(BaseModel):
    """One queue message: an import job (`job`, `action`) or one question to embed (`exam`, `number`)."""

    job: str = ""
    action: str = "process"
    exam: str = ""
    number: int = 0
    operation: str | None = None


async def run_import(request: ImportRequest) -> str:
    with trace.get_tracer("certprepper.import").start_as_current_span(f"certprepper.{request.action}") as span:
        span.set_attribute("certprepper.job", request.job or request.exam)
        await asyncio.to_thread(handle_content, request.model_dump_json(exclude_defaults=True))
    return f"{request.action} {request.job or request.exam} finished"


if __name__ == "__main__":
    serve(WORKFLOW_NAME, ImportRequest, "run-import", run_import)
