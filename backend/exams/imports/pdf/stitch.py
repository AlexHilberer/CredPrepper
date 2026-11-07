"""Joins the items of overlapping page windows into whole questions and panels (deterministic, no model)."""

import re

from exams.imports.pdf.scenario import hoist_scenarios

GENERIC_TITLES = {"", "case study", "scenario", "case", "overview", "background"}
CUT = ("cut_after", "both")


def pages_of(item):
    """The page numbers a copy of an item says it appears on, with the pages of its figures."""
    return {page for page in item.get("pages") or [] if isinstance(page, int)} | {
        figure["page"] for figure in item["figures"]
    }


def score(item):
    """Prefers the copy that is complete, then the one with the most text, options, figures and an answer."""
    return (
        (item["completeness"] == "complete") * 1000
        + len(item["stem"])
        + 50 * len(item["options"])
        + 20 * len(item["figures"])
        + 10 * bool(item["answer_site"])
    )


def panel_title(item, taken):
    """A specific title: the model's own, else the first words of the text, else a numbered fallback."""
    title = item["title"].strip()
    if title.lower() not in GENERIC_TITLES:
        return title
    words = re.sub(r"[#*_`>|\n]+", " ", item["stem"]).split()[:6]
    kind = "Case study" if item["question_type"] == "case_study" else "Scenario"
    return " ".join(words) if len(words) >= 3 else f"{kind} {taken + 1}"


def find_panel(wanted, panels):
    """The panel whose title is `wanted` (ignoring case, or one contains the other), or None."""
    wanted = wanted.strip().lower()
    return (
        next(
            (
                panel
                for panel in panels
                if wanted
                and (
                    panel["title"].lower() == wanted
                    or wanted in panel["title"].lower()
                    or panel["title"].lower() in wanted
                )
            ),
            None,
        )
        if wanted
        else None
    )


def mentioned_panel(item, panels):
    """The panel a question names in its case_study field (older reads: a 'panel: <title>' note in its issues)."""
    if item.get("case_study", "").strip():
        return find_panel(item["case_study"], panels)
    for issue in item["issues"]:
        found = re.match(r"\s*panel:\s*(.+)", issue, re.I)
        if found:
            return find_panel(found.group(1), panels)
    return None


def is_continuation(item):
    """Running text without options, figures, an answer or a question: the rest of a case study or scenario."""
    return not item["options"] and not item["figures"] and not item["answer_site"] and not looks_like_question(item)


def looks_like_question(item):
    """A fragment that asks something: it has options or figures, a question mark, or the usual wording."""
    return bool(
        item["options"]
        or item["figures"]
        or "?" in item["stem"]
        or re.search(r"\b(should you|select|choose|complete|which|what)\b", item["stem"], re.I)
    )


def join_fragment(question, fragment):
    question["stem"] = f"{question['stem']}\n{fragment['stem']}".strip()
    question["options"] = question["options"] + fragment["options"]
    question["figures"] = question["figures"] + fragment["figures"]
    question["answer_site"] = question["answer_site"] or fragment["answer_site"]
    question["answer_community"] = question["answer_community"] or fragment["answer_community"]
    question["explanation"] = question["explanation"] or fragment["explanation"]
    question["completeness"] = "complete"
    question["pages"] = sorted(pages_of(question) | pages_of(fragment))


ANSWER_FIELDS = ("answer_site", "answer_community", "explanation")


def has_answer(question):
    return bool(question["answer_site"] or question["answer_community"])


def is_answer_only(item):
    """A number-less item that only carries an answer or explanation: the top of the next page after a question."""
    return (
        not item["options"]
        and not item["figures"]
        and not looks_like_question(item)
        and bool(item["answer_site"] or item["answer_community"] or item["explanation"])
    )


def fill_answers(target, source):
    """Copies the answer fields `target` lacks from another copy or fragment of the same question."""
    for field in ANSWER_FIELDS:
        target[field] = target[field] or source[field]
    if target["community_share"] is None:
        target["community_share"] = source["community_share"]
    target["pages"] = sorted(pages_of(target) | pages_of(source))


def stitch(windows):
    """([questions in document order], [panels], [loose fragments that could not be joined]) from the
    item lists of consecutive windows.
    """
    panels, questions, loose = [], {}, []
    order = []  # keys of questions in the order they first appeared
    current = None
    previous = None  # the last numbered question seen, for joining a fragment that follows it
    pages = {}  # every page any copy of a question was seen on
    for items in windows:
        for item in items:
            if item["kind"] == "noise":
                continue
            if item["kind"] == "panel":
                match = next(
                    (
                        panel
                        for panel in panels
                        if item["stem"][:80] == panel["stem"][:80]
                        or (item["title"].strip() and item["title"].strip().lower() == panel["title"].lower())
                    ),
                    None,
                )
                if match:
                    if len(item["stem"]) > len(match["stem"]):
                        match["stem"] = item["stem"]
                    current = match
                else:
                    current = {**item, "title": panel_title(item, len(panels))}
                    panels.append(current)
                continue
            if item["number"] is None:
                if previous is not None and previous["completeness"] in CUT:
                    join_fragment(previous, item)
                elif previous is not None and is_answer_only(item) and not has_answer(previous):
                    fill_answers(previous, item)
                elif not item["stem"].strip() and not item["options"] and not item["figures"]:
                    pass  # nothing in it
                elif current is not None and is_continuation(item):
                    current["stem"] = f"{current['stem']}\n\n{item['stem']}".strip()
                else:
                    loose.append(item)
                continue
            key = (item["topic"].strip().lower(), item["number"])
            pages[key] = pages.get(key, set()) | pages_of(item)
            panel = mentioned_panel(item, panels) or None
            if key not in questions:
                order.append(key)
                questions[key] = {**item, "panel": panel["title"] if panel else None}
            elif score(item) > score(questions[key]):
                older = questions[key]
                questions[key] = {**item, "panel": panel["title"] if panel else older["panel"]}
                fill_answers(questions[key], older)
            else:
                fill_answers(questions[key], item)
            previous = questions[key]
    result = [questions[key] for key in order]
    for key in order:
        questions[key]["pages"] = sorted(pages[key] | set(questions[key].get("pages") or []))
    for question in result:
        if question["completeness"] != "complete":
            question["issues"] = question["issues"] + ["The question looks cut off; check its text and options."]
    hoist_scenarios(result, panels)
    return result, panels, loose
