import re

from .store import catalog, questions

OLD_ASSET_PATH = re.compile(r"(?<![\w/])/(media|uploads)/")


def rewrite(value):
    if isinstance(value, str):
        return OLD_ASSET_PATH.sub(r"/api/\1/", value)
    if isinstance(value, list):
        return [rewrite(item) for item in value]
    if isinstance(value, dict):
        return {key: rewrite(item) for key, item in value.items()}
    return value


def migrate():
    changed_questions = changed_panels = changed_exams = 0
    for exam in catalog.list_exams():
        changed = False
        description = rewrite(exam.description)
        if description != exam.description:
            exam.description = description
            catalog.save_exam(exam)
            changed_exams += 1
            changed = True
        for panel in catalog.list_panels(exam.slug):
            html, markdown = rewrite(panel.html), rewrite(panel.markdown)
            if (html, markdown) != (panel.html, panel.markdown):
                panel.html, panel.markdown = html, markdown
                catalog.save_panel(panel)
                changed_panels += 1
                changed = True
        rows = questions.scan(exam.slug)
        for start in range(0, len(rows), questions.FETCH_SIZE):
            refs = [(exam.slug, row["number"]) for row in rows[start:start + questions.FETCH_SIZE]]
            for question in questions.fetch(refs).values():
                before = (question.stem, question.explanation, question.answer_text, question.payload)
                after = tuple(rewrite(value) for value in before)
                if after != before:
                    question.stem, question.explanation, question.answer_text, question.payload = after
                    questions.save_question(question)
                    changed_questions += 1
                    changed = True
        if changed:
            catalog.recount(exam.slug)
    return changed_exams, changed_panels, changed_questions
