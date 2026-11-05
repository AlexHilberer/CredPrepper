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


def breakable_escape(text):
    """Escape single-line text (whitespace collapsed) and let long words such as resource paths wrap."""
    words = []
    for word in str(text).split():
        if len(word) < MIN_BREAK_LENGTH:
            words.append(latex_escape(word))
        else:
            words.append(
                "".join(
                    latex_escape(character) + ("\\allowbreak{}" if character in WORD_BREAK_AFTER else "")
                    for character in word
                )
            )
    return " ".join(words)


def code_block(text):
    """Monospaced code as ordinary LaTeX (not verbatim), so a question body can be typeset twice."""
    lines = []
    for line in text.split("\n"):
        indent = len(line) - len(line.lstrip(" "))
        escaped = "".join(
            latex_escape(character) + ("\\allowbreak{}" if character in BREAK_AFTER else "")
            for character in line.lstrip(" ")
        )
        lines.append("~" * indent + escaped if line.strip() else "\\mbox{}")
    return "\\begin{codetext}\n" + "\\par\n".join(lines) + "\n\\end{codetext}"
