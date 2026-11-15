import re

SPECIAL_CHARACTERS = {
    "\\": r"\textbackslash{}",
    "&": r"\&",
    "%": r"\%",
    "$": r"\$",
    "#": r"\#",
    "_": r"\_",
    "{": r"\{",
    "}": r"\}",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
}


def latex_escape(text):
    """Escape plain text so LaTeX prints it literally."""
    return "".join(SPECIAL_CHARACTERS.get(character, character) for character in str(text))


BREAK_AFTER = "/.-=,;:()[]"
WORD_BREAK_AFTER = "/.:=_-"
MIN_BREAK_LENGTH = 20


def tilde_indent(line):
    """Turn leading spaces into non-breaking ones, which LaTeX would otherwise drop."""
    return re.sub(r"^ +", lambda spaces: "~" * len(spaces.group()), line)


def escape_with_breaks(text, break_after):
    return "".join(
        latex_escape(character) + ("\\allowbreak{}" if character in break_after else "") for character in text
    )


def breakable_escape(text):
    """Escape single-line text (whitespace collapsed) and let long words such as resource paths wrap."""
    words = []
    for word in str(text).split():
        if len(word) < MIN_BREAK_LENGTH:
            words.append(latex_escape(word))
        else:
            words.append(escape_with_breaks(word, WORD_BREAK_AFTER))
    return " ".join(words)


def code_block(text):
    """Monospaced code as ordinary LaTeX (not verbatim), so a question body can be typeset twice."""
    lines = []
    for line in text.split("\n"):
        lines.append(tilde_indent(escape_with_breaks(line, BREAK_AFTER)) if line.strip() else "\\mbox{}")
    return "\\begin{codetext}\n" + "\\par\n".join(lines) + "\n\\end{codetext}"
