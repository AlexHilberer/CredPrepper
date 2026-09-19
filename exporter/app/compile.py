import logging
import os
import subprocess

LOG = logging.getLogger(__name__)
RUNS = 2
TIMEOUT_SECONDS = 900
# Writes stay inside the working directory and shell escape is off; reads cannot be restricted
# because luaotfload loads its font cache by absolute path, and content never reaches TeX unescaped.
SAFE_ENVIRONMENT = {**os.environ, "openout_any": "p"}


class CompileError(Exception):
    pass


def compile_pdf(latex, workdir):
    """Typeset the document twice (for page references) and return the PDF bytes."""
    (workdir / "export.tex").write_text(latex, encoding="utf-8")
    command = ["lualatex", "-interaction=nonstopmode", "-halt-on-error", "-no-shell-escape", "export.tex"]
    for run in range(RUNS):
        # The first run only collects page references, so it can skip writing the PDF.
        flags = ["-draftmode"] if run < RUNS - 1 else []
        result = subprocess.run(command[:1] + flags + command[1:], cwd=workdir, capture_output=True, text=True, timeout=TIMEOUT_SECONDS, env=SAFE_ENVIRONMENT)
        if result.returncode != 0:
            LOG.error("lualatex failed:\n%s", result.stdout[-4000:])
            raise CompileError("The PDF could not be typeset.")
    return (workdir / "export.pdf").read_bytes()
