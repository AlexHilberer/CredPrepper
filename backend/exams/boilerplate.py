"""Removes exam-practice boilerplate and known case study text from question stems by word overlap (Jaccard), ignoring case, punctuation and line breaks."""
import re

SENTENCE_OVERLAP = 0.75
PARAGRAPH_OVERLAP = 0.6
MIN_SENTENCE_WORDS = 5
MIN_PARAGRAPH_CHARS = 40

PARAGRAPHS = re.compile(r"\n\s*\n")
SENTENCES = re.compile(r"(?<=[.!?])\s+")
STRUCTURED = re.compile(r"```|^\s*\|", re.M)
WORDS = re.compile(r"[a-z0-9]+")

# Text that sits in front of scenario based questions and case studies in exam practice material.
KNOWN_TEXT = """
Note: This question is part of a series of questions that present the same scenario. Each question in the series contains a unique solution that might meet the stated goals. Some question sets might have more than one correct solution, while others might not have a correct solution.
After you answer a question in this section, you will NOT be able to return to it. As a result, these questions will not appear in the review screen.
Note: This question is part of a series of questions that use the same or similar answer choices. An answer choice may be correct for more than one question in the series. Each question is independent of the other questions in this series. Information and details provided in a question apply only to that question.
This is a case study. Case studies are not timed separately. You can use as much exam time as you would like to complete each case. However, there may be additional case studies and sections on this exam. You must manage your time to ensure that you are able to complete all questions included on this exam in the time provided.
To answer the questions included in a case study, you will need to reference information that is provided in the case study. Case studies might contain exhibits and other resources that provide more information about the scenario that is described in the case study. Each question is independent of the other questions in this case study.
At the end of this case study, a review screen will appear. This screen allows you to review your answers and to make changes before you move to the next section of the exam. After you begin a new section, you cannot return to this section.
To start the case study - To display the first question in this case study, click the Next button. Use the buttons in the left pane to explore the content of the case study before you answer the questions. Clicking these buttons displays information such as business requirements, existing environment, and problem statements. If the case study has an All Information tab, note that the information displayed is identical to the information displayed on the subsequent tabs. When you are ready to answer a question, click the Question button to return to the question.
"""


def words(text):
    """The lowercase alphanumeric words of a text as a set: case, punctuation and spacing do not matter."""
    return set(WORDS.findall(text.lower()))


def overlap(first, second):
    return len(first & second) / len(first | second) if first and second else 0.0


def same_text(first, second, jaccard=0.5, containment=0.8, min_words=15):
    """Whether two word sets are the same text: close by Jaccard, or the smaller one almost entirely inside the other (a scenario with its tables written out against one that shows them as pictures). Short texts only count by Jaccard."""
    if overlap(first, second) >= jaccard:
        return True
    smaller = min(len(first), len(second))
    return smaller >= min_words and len(first & second) / smaller >= containment


def sentences_of(text):
    return [sentence for sentence in SENTENCES.split(" ".join(text.split())) if sentence]


KNOWN_SENTENCES = [words(sentence) for sentence in sentences_of(KNOWN_TEXT)]


def is_known_sentence(sentence):
    tokens = words(sentence)
    return len(tokens) >= MIN_SENTENCE_WORDS and any(overlap(tokens, known) >= SENTENCE_OVERLAP for known in KNOWN_SENTENCES)


def strip_boilerplate(text):
    """`text` without the known exam-practice sentences; other text, code and tables stay as they were."""
    if not isinstance(text, str) or len(text) < MIN_PARAGRAPH_CHARS:
        return text
    kept, changed = [], False
    for paragraph in PARAGRAPHS.split(text):
        if STRUCTURED.search(paragraph):
            kept.append(paragraph)
            continue
        sentences = sentences_of(paragraph)
        remaining = [sentence for sentence in sentences if not is_known_sentence(sentence)]
        if len(remaining) == len(sentences):
            kept.append(paragraph)
            continue
        changed = True
        if remaining:
            kept.append(" ".join(remaining))
    return "\n\n".join(kept).strip() if changed else text


def plain(text):
    """Text of a case study stored as HTML or Markdown, without the tags."""
    return re.sub(r"<[^>]+>", " ", text or "")


def paragraphs_of(text):
    """The paragraphs of a case study long enough to compare, as plain text."""
    return [" ".join(part.split()) for part in PARAGRAPHS.split(plain(text)) if len(" ".join(part.split())) >= MIN_PARAGRAPH_CHARS]


def known_paragraphs(texts):
    """[word set] of the paragraphs of known case studies, to compare questions with."""
    return [words(paragraph) for text in texts for paragraph in paragraphs_of(text)]


def drop_known(text, known, keep_last=0):
    """`text` without the paragraphs that are near copies of a known case study paragraph (`known_paragraphs`); the last `keep_last` paragraphs always stay."""
    if not known or not isinstance(text, str):
        return text
    parts = PARAGRAPHS.split(text)
    protected = len(parts) - keep_last
    kept = []
    for position, paragraph in enumerate(parts):
        tokens = words(paragraph)
        if position < protected and len(paragraph.strip()) >= MIN_PARAGRAPH_CHARS and any(overlap(tokens, other) >= PARAGRAPH_OVERLAP for other in known):
            continue
        kept.append(paragraph)
    return "\n\n".join(kept).strip()
