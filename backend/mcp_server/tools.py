"""The tools an assistant gets. Every call acts as the person who signed in, and every call checks that
the person still exists.
"""

import json

from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.mcpserver import Image
from mcp.server.mcpserver.exceptions import ToolError
from mcp_types import ToolAnnotations
from starlette.concurrency import run_in_threadpool

from config.system_config import setting
from exams.assistants.mcp_data import service
from exams.store import files
from exams.store import users as user_store

MAX_PICTURES = setting("assistant", "max_pictures")
MAX_PICTURE_BYTES = setting("assistant", "max_picture_kb") * 1024
READ = ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False)
WRITE = ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=True, openWorldHint=False)
CONTAINERS = (("/api/media/", "media"), ("/api/uploads/", "uploads"))


def current_person():
    token = get_access_token()
    person = user_store.get_user(token.subject) if token and token.subject else None
    if person is None:
        raise ToolError("Your access to CertPrepper is no longer valid. Connect the assistant again.")
    return person


async def run(function, *args, **kwargs):
    """Runs a service call as the signed-in person, off the event loop; what an assistant should be
    told goes back as a tool error.
    """
    try:
        return await run_in_threadpool(lambda: function(current_person(), *args, **kwargs))
    except service.AssistantError as problem:
        raise ToolError(str(problem)) from problem


def picture_bytes(link):
    """The bytes of a picture of a question, only from our own image containers, only when small enough."""
    for prefix, container in CONTAINERS:
        if link.startswith(prefix):
            data = files.get(container, link[len(prefix) :])
            return data if data is not None and len(data) <= MAX_PICTURE_BYTES else None
    return None


def picture_format(data):
    if data[:4] == b"\x89PNG":
        return "png"
    if data[:3] == b"GIF":
        return "gif"
    return "webp" if data[:4] == b"RIFF" and data[8:12] == b"WEBP" else "jpeg"


def with_pictures(shown):
    """The question as text, followed by its first pictures as images."""
    content, sent = [], 0
    for number, picture in enumerate(shown.get("pictures", []), 1):
        data = picture_bytes(picture["link"]) if sent < MAX_PICTURES else None
        picture["included"] = data is not None
        picture.pop("link")
        if data is not None:
            sent += 1
            content.append(Image(data=data, format=picture_format(data)))
    return [json.dumps(shown, ensure_ascii=False), *content]


def register_tools(server):
    @server.tool(annotations=READ)
    async def list_exams(query: str = "") -> str:
        """Lists the exams that can be practised, with how many questions each has and how many the
        person answered. `query` searches provider, code and title.
        """
        return json.dumps(await run(service.list_exams, query), ensure_ascii=False)

    @server.tool(annotations=READ)
    async def get_exam(exam: str) -> str:
        """Shows an exam (by its code, such as AZ-900): its areas with the questions available and the
        person's progress, and where they stopped last time.
        """
        return json.dumps(await run(service.overview, exam), ensure_ascii=False)

    @server.tool(annotations=READ)
    async def next_question(exam: str, areas: list[str] | None = None, focus: str = "unanswered") -> list:
        """Gives exactly one random question of the exam without its answer; call it again only after
        this question was answered with check_answer, never to collect several questions. `focus` is
        'unanswered' (default, so practice continues where the person left off), 'mistakes' (repeat
        what they got wrong) or 'any'. `areas` limits the choice to those areas.
        """
        return with_pictures(await run(service.next_question, exam, areas, focus))

    @server.tool(annotations=READ)
    async def repeat_question(question_token: str) -> list:
        """Gives the same question again, for when the person asks to hear it once more."""
        return with_pictures(await run(service.repeat_question, question_token))

    @server.tool(annotations=WRITE)
    async def check_answer(question_token: str, answer: str | list | dict | None = None) -> str:
        """Checks the person's answer, saves it as progress and returns the correct answers and the
        explanation. The answer is letters for a multiple choice (['A','C']), the chosen option per
        blank ({'<blank id>': '<option>'}), the item per target ({'<target id>': '<item>'}) or one
        value per statement (['Yes','No']). Leave it empty when the person gives up.
        """
        return json.dumps(await run(service.check_answer, question_token, answer), ensure_ascii=False)
