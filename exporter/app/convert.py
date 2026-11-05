import re
import subprocess
from pathlib import Path

from .compile import tool_environment
from .latex import code_block

LUA_FILTER = Path(__file__).with_name("fragments.lua")
FRAGMENT = re.compile(r"%%FRAGMENT-START (frag\d+)\n(.*?)%%FRAGMENT-END \1", re.S)
MARKDOWN_IMAGE = re.compile(r"!\[([^\]]*)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
HTML_IMAGE = re.compile(r"<img\b[^>]*?\bsrc=\"([^\"]+)\"[^>]*>", re.I)
MISSING_IMAGE_MARKDOWN = "*[image not available]*"
MISSING_IMAGE_HTML = "<em>[image not available]</em>"
LONGTABLE = re.compile(r"\\begin\{longtable\}\[\]\{([^\n]*)\}\n(.*?)\\end\{longtable\}", re.S)
TABLE_REPEATS = re.compile(r"\\end(first)?head|\\end(last)?foot")
LAST_FOOT_RULE = re.compile(r"\\bottomrule(\\noalign\{\})?\s*\\endlastfoot")
IMAGE_COMMAND = re.compile(r"\\includegraphics(\[[^\]]*\])?\{")
HEADING = re.compile(r"\\(?:(?:sub)*section|paragraph|subparagraph)\*?\{")
VERBATIM = re.compile(r"\\begin\{verbatim\}\n(.*?)\n?\\end\{verbatim\}", re.S)
FIGURE = re.compile(r"\\(begin|end)\{figure\}(\[[^\]]*\])?")
# Raw TeX and $-math are disabled: content can never inject LaTeX, and $ is used for prices and variables here.
FORMATS = {
    "markdown": "markdown-raw_tex-raw_attribute-implicit_figures-tex_math_dollars-tex_math_single_backslash",
    "html": "html-raw_tex",
}


def localize_images(text, images, source_format):
    """Point image links at downloaded files; drop images we could not fetch."""
    if source_format == "markdown":

        def replace(match):
            local = images.get(match.group(2))
            return f"![{match.group(1)}]({local})" if local else MISSING_IMAGE_MARKDOWN

        return MARKDOWN_IMAGE.sub(replace, text)

    def replace_html(match):
        local = images.get(match.group(1))
        return f'<img src="{local}">' if local else MISSING_IMAGE_HTML

    return HTML_IMAGE.sub(replace_html, text)


def tabularize(latex):
    """Turn pandoc's longtables into plain tables, because longtable cannot live inside a box."""

    def replace(match):
        body = match.group(2)
        has_bottom_rule = bool(LAST_FOOT_RULE.search(body))
        body = TABLE_REPEATS.sub("", LAST_FOOT_RULE.sub("", body))
        closing = "\\bottomrule\n" if has_bottom_rule else ""
        return f"\\begin{{tablebox}}\\begin{{tabular}}{{{match.group(1)}}}\n{body}{closing}\\end{{tabular}}\\end{{tablebox}}"

    return LONGTABLE.sub(replace, latex)


def tidy(latex):
    """Adapt pandoc output to the booklet: bounded images, boxed tables, quiet headings, plain-text code."""
    latex = IMAGE_COMMAND.sub(r"\\examimage{", tabularize(latex))
    latex = HEADING.sub(r"\\minisec{", latex)
    # Floats are not allowed inside boxes, so figures become plain centred blocks.
    latex = FIGURE.sub(lambda match: f"\\{match.group(1)}{{center}}", latex).replace("\\caption{", "\\examcaption{")
    return VERBATIM.sub(lambda match: code_block(match.group(1)), latex).strip()


class ConvertError(Exception):
    pass


def to_latex(fragments, source_format, images=None):
    """Convert {key: text} from markdown or html to {key: latex} in a single pandoc run."""
    if not fragments:
        return {}
    keys = {f"frag{index}": key for index, key in enumerate(fragments)}
    texts = {name: localize_images(fragments[key] or "", images or {}, source_format) for name, key in keys.items()}
    if source_format == "markdown":
        document = "\n\n".join(f"::: {{#{name}}}\n{text}\n:::" for name, text in texts.items())
    else:
        document = "".join(f'<div id="{name}">{text}</div>' for name, text in texts.items())
    try:
        result = subprocess.run(
            [
                "pandoc",
                "-f",
                FORMATS[source_format],
                "-t",
                "latex",
                "--wrap=preserve",
                "--no-highlight",
                "--lua-filter",
                str(LUA_FILTER),
            ],
            input=document,
            capture_output=True,
            text=True,
            check=True,
            timeout=300,
            env=tool_environment(),
        )
    except subprocess.CalledProcessError as error:
        raise ConvertError(
            f"Converting the {source_format} text failed: {(error.stderr or '').strip()[-400:] or 'pandoc stopped without a message.'}"
        ) from error
    except subprocess.TimeoutExpired as error:
        raise ConvertError(f"Converting the {source_format} text took longer than 5 minutes.") from error
    converted = {name: tidy(body) for name, body in FRAGMENT.findall(result.stdout)}
    return {key: converted.get(name, "") for name, key in keys.items()}
