import asyncio
import os
import sys

import django
from agent_framework import Executor, Workflow, WorkflowBuilder, WorkflowContext, handler
from agent_framework_foundry_hosting import (
    CheckpointStoreProvider,
    HostedResponseRequest,
    ResponsesHostServer,
    WorkflowTurn,
)
from azure.ai.agentserver.core.tasks import set_resilient_tasks_enabled
from azure.ai.agentserver.responses import ResponsesServerOptions
from opentelemetry import trace
from pydantic import BaseModel

sys.path.insert(0, os.environ.get("BACKEND_PATH", "/app/backend"))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from exams.management.commands.process_imports import handle_content  # noqa: E402

WORKFLOW_NAME = "import-v1"


class ImportRequest(BaseModel):
    """One queue message: an import job (`job`, `action`) or one question to embed (`exam`, `number`)."""

    job: str = ""
    action: str = "process"
    exam: str = ""
    number: int = 0
    operation: str | None = None


class RunImport(Executor):
    def __init__(self) -> None:
        super().__init__(id="run-import")

    @handler
    async def run(self, request: ImportRequest, ctx: WorkflowContext[None, str]) -> None:
        with trace.get_tracer("certprepper.import").start_as_current_span(f"certprepper.{request.action}") as span:
            span.set_attribute("certprepper.job", request.job or request.exam)
            await asyncio.to_thread(handle_content, request.model_dump_json(exclude_defaults=True))
        await ctx.yield_output(f"{request.action} {request.job or request.exam} finished")


def build_workflow(request: HostedResponseRequest) -> Workflow:
    step = RunImport()
    return WorkflowBuilder(name=WORKFLOW_NAME, start_executor=step, output_from=[step]).build()


async def parse_response(request: HostedResponseRequest) -> WorkflowTurn[ImportRequest]:
    return WorkflowTurn(input=ImportRequest.model_validate_json(await request.get_input_text() or ""))


def main() -> None:
    set_resilient_tasks_enabled(True)
    ResponsesHostServer(
        workflow=build_workflow,
        parse_response=parse_response,
        checkpoint_store_provider=CheckpointStoreProvider(
            allowed_checkpoint_types=[f"{ImportRequest.__module__}:{ImportRequest.__qualname__}"]
        ),
        options=ResponsesServerOptions(resilient_background=True),
    ).run()


if __name__ == "__main__":
    main()
