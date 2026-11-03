"""Turns stitched PDF questions into questions of the import format: plain choices directly, the rest through the converter."""
import hashlib
import io
import json
import re

from django.conf import settings

from ..boilerplate import strip_boilerplate
from ..question_validation import VALIDATORS, Errors
from ..store import files
from ..uploads import CONTENT_TYPES
from . import llm, pdf_shots
from .pdf_extract import page_blob
from .pdf_prompts import CONVERT_SCHEMA, CONVERT_SYSTEM
from .processing import image_prefix

REPAIRS = 2
COMMUNITY_SHARE = 0.6
LOW_CONFIDENCE = 0.6
PADDING = 0.02
ANSWER_WORDS = re.compile(r"correct|answer|selected|the", re.I)


def letters_of(text):
    """The option letters named in an answer such as 'AC', 'A, C' or 'Correct Answer: B'."""
    return sorted(set(re.findall(r"[A-Z]", ANSWER_WORDS.sub("", text or ""))))


def crop(job_id, figure):
    """JPEG bytes of a figure cut from its page render (with a little margin); the whole page when the box makes no sense; None without a page."""
    from PIL import Image

    page = files.get("imports", page_blob(job_id, figure["page"], "jpg"))
    if page is None:
        return None
    image = Image.open(io.BytesIO(page))
    width, height = image.size
    box = figure["box"]
    usable = len(box) == 4 and all(isinstance(value, (int, float)) for value in box) and box[2] - box[0] > 0.02 and box[3] - box[1] > 0.02
    x0, y0, x1, y1 = (min(max(value, 0.0), 1.0) for value in ((box[0] - PADDING, box[1] - PADDING, box[2] + PADDING, box[3] + PADDING) if usable else (0, 0, 1, 1)))
    buffer = io.BytesIO()
    image.crop((int(x0 * width), int(y0 * height), int(x1 * width), int(y1 * height))).convert("RGB").save(buffer, "JPEG", quality=85)
    return buffer.getvalue()


def store_image(job_id, data):
    """Stage image bytes in the job and return the Markdown-ready link."""
    name = f"{hashlib.sha1(data).hexdigest()[:20]}.jpg"
    files.put("imports", f"{job_id}/images/{name}", data, CONTENT_TYPES["jpg"])
    return f"{image_prefix(job_id)}{name}"


def figures_of(job_id, question):
    """[(role, bytes, link)] for the question's figures that could be cut out."""
    found = []
    for figure in question["figures"]:
        data = crop(job_id, figure)
        if data:
            found.append((figure["role"], data, store_image(job_id, data)))
    return found


def with_images(text, links, label):
    return text + "".join(f"\n\n![{label}]({link})" for link in links)


def answer_letters(question):
    """(letters to use, notes): the source's answer, or the community's when most voters disagree with it."""
    site, community, share = letters_of(question["answer_site"]), letters_of(question["answer_community"]), question["community_share"] or 0
    notes = []
    if community and site and community != site:
        notes.append(f"Source answer {''.join(site)}; the community prefers {''.join(community)} ({round(share * 100)}%).")
        if share >= COMMUNITY_SHARE:
            notes.append("The community answer is used.")
            return community, notes
    return (site or community), notes


def direct_choice(question, figures):
    """The question as a plain multiple choice, or None when it has no usable options or answer."""
    options = [option for option in question["options"] if option["text"].strip()]
    position = {option["label"].strip().upper()[:1]: chr(ord("A") + index) for index, option in enumerate(options)}
    letters, notes = answer_letters(question)
    answers = sorted(position[letter] for letter in letters if letter in position)
    if len(options) < 2 or not answers:
        return None
    exhibits = [link for role, _, link in figures if role == "exhibit"]
    return {
        "type": "multiple_choice", "stem": with_images(question["stem"], exhibits, "Exhibit"), "explanation": question["explanation"],
        "payload": {"choices": [{"text": option["text"]} for option in options], "answers": answers}, "issues": notes,
    }


def problems_of(result):
    errors = Errors()
    if not result["stem"].strip():
        errors.add("stem", "The question text is empty.")
    if result["type"] == "answer_reveal" and not result["answer_text"].strip():
        errors.add("answer_text", "The answer is empty.")
    VALIDATORS[result["type"]](result["payload"], errors)
    return errors.messages


def convert_parts(question, figures):
    shown = {key: question[key] for key in ("number", "question_type", "stem", "options", "answer_site", "explanation", "issues")}
    parts = [llm.text_part("Extracted question:\n" + json.dumps(shown, ensure_ascii=False))]
    for number, (role, data, _) in enumerate(figures, 1):
        parts += [llm.text_part(f"Image {number} role={role}"), llm.image_part(data)]
    return parts


RESCUE_NOTE = """
A first attempt could not turn this question into something a learner can answer, or its answer was only a picture. The earlier conversation turns are worked examples: hotspots whose lists and correct selections exist only in pictures, and the question we made of each. Convert this one the same way: read every entry of the lists in the question picture, read the selections in the answer picture, and pick the most interactive type. Use answer_reveal only when no other type can hold it, and then transcribe the answer picture into text."""


def ask(system, parts, shots=(), repairs=0):
    """(result, Usage) of one converter call; with `repairs`, a result that fails the validators is sent back with its problems that many times."""
    usage = llm.Usage()
    result, used = llm.chat(system, parts, CONVERT_SCHEMA, deployment=settings.FOUNDRY_VERIFY_DEPLOYMENT, effort="medium", shots=shots)
    usage.add(used)
    for _ in range(repairs):
        problems = problems_of(result)
        if not problems:
            break
        again = parts + [llm.text_part(feedback(result, problems))]
        result, used = llm.chat(system, again, CONVERT_SCHEMA, deployment=settings.FOUNDRY_VERIFY_DEPLOYMENT, effort="medium", shots=shots)
        usage.add(used)
    return result, usage


def feedback(result, problems):
    return f"Your previous answer:\n{json.dumps(result, ensure_ascii=False)}\n" + (f"It fails these checks: {json.dumps(problems)}\nFix exactly these problems and keep everything else." if problems else "It is reveal-only; try to express it as one of the other types.")


def needs_rescue(result):
    return result["type"] == "answer_reveal" or bool(problems_of(result))


def better(first, second):
    """The valid attempt; when both are valid, the second only if it is no longer reveal-only (or supplies the text answer the first lacked); when neither is, the first."""
    first_valid, second_valid = not problems_of(first), not problems_of(second)
    if first_valid != second_valid:
        return first if first_valid else second
    if first_valid and first["type"] == "answer_reveal" and (second["type"] != "answer_reveal" or not first["answer_text"].strip()):
        return second
    return first


def convert(question, figures):
    """(result of the converter, Usage): one call guided by worked examples of the question's type; a reveal-only or invalid result goes to a second pass with every example, the failure as feedback, and repairs."""
    parts = convert_parts(question, figures)
    kind = question["question_type"] if question["question_type"] in ("dropdown", "drag_drop", "statements") else None
    first, usage = ask(CONVERT_SYSTEM, parts, pdf_shots.worked_examples(kind))
    if not needs_rescue(first):
        return first, usage
    second, used = ask(CONVERT_SYSTEM + RESCUE_NOTE, parts + [llm.text_part(feedback(first, problems_of(first)))], pdf_shots.worked_examples(), REPAIRS)
    usage.add(used)
    return better(first, second), usage


def converted(question, figures, result):
    """The converter's result as a question of the import format, with the pictures it asked to keep."""
    kept = [figures[number - 1][2] for number in dict.fromkeys(result.get("keep_images", [])) if 1 <= number <= len(figures) and figures[number - 1][0] == "exhibit"]
    answers = [link for role, _, link in figures if role == "answer"]
    answer_text, notes = result["answer_text"], list(result["notes"])
    if result["type"] == "answer_reveal" and not answer_text.strip() and answers:
        answer_text = with_images("", answers, "Answer").strip()
        notes.append("The answer is only an image; transcribe it into text if you can.")
    return {"type": result["type"], "stem": with_images(result["stem"], kept, "Exhibit"), "explanation": result["explanation"] or question["explanation"], "answer_text": answer_text, "payload": result["payload"], "issues": notes}


def build_question(job_id, question):
    """(question of the import format, Usage) for one stitched question."""
    figures = figures_of(job_id, question)
    built, usage = (direct_choice(question, figures) if question["question_type"] == "multiple_choice" else None), llm.Usage()
    if built is None:
        result, usage = convert(question, figures)
        built = converted(question, figures, result)
    notes = [issue for issue in question["issues"] if not issue.lower().startswith("panel:")]
    if question["confidence"] < LOW_CONFIDENCE:
        notes.append("Low confidence reading; check the whole question.")
    built["issues"] = list(dict.fromkeys(built["issues"] + notes))
    if question["panel"]:
        built["panel"] = question["panel"]
    built["area"] = question["topic"].strip()
    built["stem"] = strip_boilerplate(built["stem"])
    return built, usage
