import asyncio
import logging
import os
import sys
import time
import uuid
from pathlib import Path
from typing import Literal

import django
from agent_framework import (
    Agent,
    Content,
    Executor,
    MCPStreamableHTTPTool,
    Message,
    Workflow,
    WorkflowBuilder,
    WorkflowContext,
    handler,
)
from agent_framework.openai import OpenAIChatClient
from agent_framework_foundry_hosting import (
    CheckpointStoreProvider,
    HostedResponseRequest,
    ResponsesHostServer,
    WorkflowTurn,
)
from azure.ai.agentserver.core.tasks import set_resilient_tasks_enabled
from azure.ai.agentserver.responses import ResponsesServerOptions
from azure.identity import DefaultAzureCredential
from opentelemetry import trace
from pydantic import BaseModel

sys.path.insert(0, os.environ.get("BACKEND_PATH", "/app/backend"))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from django.conf import settings  # noqa: E402

from exams.questions import verification  # noqa: E402
from exams.store import catalog, questions  # noqa: E402

WORKFLOW_NAME = "verify-v1"
LEARN_URL = os.environ.get("LEARN_MCP_URL", "https://learn.microsoft.com/api/mcp")
PARALLEL = int(os.environ.get("VERIFY_PARALLEL", "3"))
INSTRUCTIONS = (Path(__file__).parent / "prompt.md").read_text(encoding="utf-8")
log = logging.getLogger("verify-agent")


class Source(BaseModel):
    url: str
    title: str = ""
    quote: str = ""


class Verdict(BaseModel):
    verdict: Literal["ok", "outdated", "answer_differs", "ambiguous", "inconclusive"]
    proposed_answer: str = ""
    corrected_stem: str = ""
    corrected_explanation: str = ""
    corrected_answers: list[str] = []
    explanation: str = ""
    sources: list[Source] = []
    confidence: float = 0.0


class VerifyRequest(BaseModel):
    """One verify-requests queue message: an exam and the question numbers to check."""

    exam: str
    numbers: list[int]


async def check_one(agent, exam, number, run_id, model):
    question = await asyncio.to_thread(questions.get_question, exam.slug, number)
    if question is None:
        return "missing"
    started = time.monotonic()
    with trace.get_tracer("certprepper.verify").start_as_current_span("certprepper.verify.question") as span:
        span.set_attribute("certprepper.exam", exam.slug)
        span.set_attribute("certprepper.number", number)
        try:
            shots = await asyncio.to_thread(verification.pictures, question)
            contents = [Content.from_text(verification.request_text(exam, question))]
            contents += [Content.from_data(data, media) for data, media in shots]
            result = await agent.run([Message("user", contents)], options={"response_format": Verdict})
            raw = (
                result.value.model_dump()
                if result.value is not None
                else {"verdict": "failed", "explanation": "No structured answer."}
            )
        except Exception as error:  # noqa: BLE001 - one failing question must not stop the exam
            log.exception("Check of %s.%s failed", exam.slug, number)
            raw = {"verdict": "failed", "explanation": f"The check failed: {error}"[:500]}
        span.set_attribute("certprepper.verdict", raw.get("verdict", ""))
    seconds = time.monotonic() - started
    try:
        saved = await asyncio.to_thread(verification.save_result, question, raw, run_id, model, seconds)
    except questions.QuestionChanged:  # someone edited it while the model worked: judge the new text, do not change it
        question = await asyncio.to_thread(questions.get_question, exam.slug, number)
        if question is None:
            return "missing"
        try:
            saved = await asyncio.to_thread(verification.save_result, question, raw, run_id, model, seconds, False)
        except questions.QuestionChanged:  # edited again: skip, it is queued again later
            return "changed"
    return saved.verdict


async def check_exam(request):
    exam = await asyncio.to_thread(catalog.get_exam, request.exam)
    if exam is None:
        return {"missing exam": 1}
    model = settings.FOUNDRY_PDF_DEPLOYMENT
    client = OpenAIChatClient(
        model=model, azure_endpoint=settings.FOUNDRY_ENDPOINT, credential=DefaultAzureCredential()
    )
    learn = MCPStreamableHTTPTool(
        name="learn",
        url=LEARN_URL,
        allowed_tools=["microsoft_docs_search", "microsoft_docs_fetch"],
        approval_mode="never_require",
        request_timeout=90,
        load_prompts=False,
    )
    run_id = uuid.uuid4().hex[:12]
    counts = {}
    gate = asyncio.Semaphore(PARALLEL)
    async with learn:
        agent = Agent(client=client, name="exam-verifier", instructions=INSTRUCTIONS, tools=[learn])

        async def one(number):
            async with gate:
                verdict = await check_one(agent, exam, number, run_id, model)
                counts[verdict] = counts.get(verdict, 0) + 1

        await asyncio.gather(*(one(number) for number in request.numbers))
    return counts


class RunVerify(Executor):
    def __init__(self) -> None:
        super().__init__(id="run-verify")

    @handler
    async def run(self, request: VerifyRequest, ctx: WorkflowContext[None, str]) -> None:
        counts = await check_exam(request)
        await ctx.yield_output(f"verify {request.exam} {counts}")


def build_workflow(request: HostedResponseRequest) -> Workflow:
    step = RunVerify()
    return WorkflowBuilder(name=WORKFLOW_NAME, start_executor=step, output_from=[step]).build()


async def parse_response(request: HostedResponseRequest) -> WorkflowTurn[VerifyRequest]:
    return WorkflowTurn(input=VerifyRequest.model_validate_json(await request.get_input_text() or ""))


def main() -> None:
    set_resilient_tasks_enabled(True)
    ResponsesHostServer(
        workflow=build_workflow,
        parse_response=parse_response,
        checkpoint_store_provider=CheckpointStoreProvider(
            allowed_checkpoint_types=[f"{VerifyRequest.__module__}:{VerifyRequest.__qualname__}"]
        ),
        options=ResponsesServerOptions(resilient_background=True),
    ).run()


if __name__ == "__main__":
    main()
