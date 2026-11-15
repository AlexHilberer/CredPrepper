import os
import sys
from collections.abc import Awaitable, Callable

from agent_framework import Executor, Workflow, WorkflowBuilder, WorkflowContext, handler
from agent_framework_foundry_hosting import (
    CheckpointStoreProvider,
    HostedResponseRequest,
    ResponsesHostServer,
    WorkflowTurn,
)
from azure.ai.agentserver.core.tasks import set_resilient_tasks_enabled
from azure.ai.agentserver.responses import ResponsesServerOptions
from pydantic import BaseModel


def django_boot() -> None:
    import django

    sys.path.insert(0, os.environ.get("BACKEND_PATH", "/app/backend"))
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    django.setup()


def serve(
    name: str, request_model: type[BaseModel], executor_id: str, work: Callable[[BaseModel], Awaitable[str]]
) -> None:
    """Hosts a one-step workflow; `work` handles the request and returns the response text."""

    class Step(Executor):
        def __init__(self) -> None:
            super().__init__(id=executor_id)

        @handler
        async def run(self, request: request_model, ctx: WorkflowContext[None, str]) -> None:
            await ctx.yield_output(await work(request))

    def build_workflow(request: HostedResponseRequest) -> Workflow:
        step = Step()
        return WorkflowBuilder(name=name, start_executor=step, output_from=[step]).build()

    async def parse_response(request: HostedResponseRequest) -> WorkflowTurn[request_model]:
        return WorkflowTurn(input=request_model.model_validate_json(await request.get_input_text() or ""))

    set_resilient_tasks_enabled(True)
    ResponsesHostServer(
        workflow=build_workflow,
        parse_response=parse_response,
        checkpoint_store_provider=CheckpointStoreProvider(
            allowed_checkpoint_types=[f"{request_model.__module__}:{request_model.__qualname__}"]
        ),
        options=ResponsesServerOptions(resilient_background=True),
    ).run()
