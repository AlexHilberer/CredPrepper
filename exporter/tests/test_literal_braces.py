from app.model import render_template


def test_unknown_double_braces_are_printed_as_escaped_text():
    latex = render_template("run: ${{ github.ref }} az {{verb}}", "code", {"verb": 1})
    assert "\\$\\{\\{ github.ref \\}\\}" in latex
    assert "\\blankgap{1}" in latex
