from app.model import render_template


def test_unknown_double_braces_are_printed_as_escaped_text():
    latex = render_template("run: ${{ github.ref }} az {{verb}}", "code", {"verb": 1})
    assert "\\$\\{\\{ github.ref \\}\\}" in latex
    assert "\\blankgap{1}" in latex


def test_a_blank_inside_literal_braces_is_still_a_blank():
    latex = render_template("ref: ${{ {{ref}} }}", "code", {"ref": 1})
    assert "\\blankgap{1}" in latex
    assert latex == "ref: \\$\\{\\{ \\blankgap{1}~\\}\\}"
