import subprocess

import pytest

from app import convert
from app.compile import CompileError, compile_pdf, error_summary

UNDEFINED = """This is LuaTeX, Version 1.18
(./export.tex
! Undefined control sequence.
<recently read> \\foo

l.123 Question 7: \\foo
                   {bar}
? 
"""


def test_the_first_latex_error_and_its_line_are_reported():
    assert error_summary(UNDEFINED) == "! Undefined control sequence. l.123 Question 7: \\foo"


def test_a_log_without_an_error_line_ends_with_its_last_lines():
    assert error_summary("one\n\ntwo\nthree\nfour\n") == "two | three | four"
    assert error_summary("") == "LaTeX stopped without a message."


def test_long_summaries_are_cut():
    assert len(error_summary("! " + "x" * 2000)) == 600


def test_a_failed_typesetting_run_says_why(tmp_path, monkeypatch):
    monkeypatch.setattr(
        subprocess, "run", lambda *args, **kwargs: subprocess.CompletedProcess(args, 1, stdout=UNDEFINED, stderr="")
    )
    with pytest.raises(CompileError, match=r"could not be typeset: ! Undefined control sequence\. l\.123"):
        compile_pdf("x", tmp_path)


def test_a_typesetting_timeout_is_named(tmp_path, monkeypatch):
    def too_slow(*args, **kwargs):
        raise subprocess.TimeoutExpired(args, 900)

    monkeypatch.setattr(subprocess, "run", too_slow)
    with pytest.raises(CompileError, match="longer than 15 minutes"):
        compile_pdf("x", tmp_path)


def test_a_pandoc_failure_carries_its_message(monkeypatch):
    def broken(*args, **kwargs):
        raise subprocess.CalledProcessError(1, "pandoc", stderr="Lua filter error: boom\n")

    monkeypatch.setattr(subprocess, "run", broken)
    with pytest.raises(convert.ConvertError, match="markdown text failed: Lua filter error: boom"):
        convert.to_latex({"stem": "text"}, "markdown")


def test_subprocesses_do_not_receive_secrets(monkeypatch):
    from app.compile import tool_environment

    monkeypatch.setenv("EXPORT_SERVICE_TOKEN", "secret")
    monkeypatch.setenv("AZURE_CLIENT_ID", "identity")
    environment = tool_environment(openout_any="p")
    assert "EXPORT_SERVICE_TOKEN" not in environment and "AZURE_CLIENT_ID" not in environment
    assert environment["openout_any"] == "p" and "PATH" in environment
