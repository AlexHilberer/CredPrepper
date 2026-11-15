from app import convert
from app.convert import tabularize, tidy, to_latex
from app.latex import latex_escape


def test_latex_escape_makes_special_characters_literal():
    assert (
        latex_escape("50% & $5 #1 a_b {x} ~ ^ \\")
        == r"50\% \& \$5 \#1 a\_b \{x\} \textasciitilde{} \textasciicircum{} \textbackslash{}"
    )


def test_fragments_are_converted_in_one_run_and_split_back():
    result = to_latex({"a": "**bold**", ("b", 1): "*italic*", "empty": ""}, "markdown")
    assert result == {"a": r"\textbf{bold}", ("b", 1): r"\emph{italic}", "empty": ""}


def test_raw_tex_in_content_is_never_executed():
    result = to_latex({"x": r"\input{/etc/passwd} $\alpha$"}, "markdown")["x"]
    assert r"\input{" not in result and r"\textbackslash" in result


def test_images_point_to_downloaded_files_or_are_dropped():
    result = to_latex(
        {"ok": "![shot](/media/a.png)", "gone": "![shot](/media/b.png)", "remote": "![x](https://evil.example/x.png)"},
        "markdown",
        {"/media/a.png": "img/0000.png"},
    )
    assert r"\examimage{img/0000.png}" in result["ok"]
    assert "image not available" in result["gone"] and "image not available" in result["remote"]
    assert "examimage" not in result["remote"]


def test_images_in_other_spellings_are_localized_or_dropped():
    images = {"/media/a.png": "img/0000.png"}
    markdown = to_latex(
        {"titled": "![a](/media/a.png 'title')", "remote": "![a](/etc/passwd 'title')", "dq": '![a](/media/a.png "t")'},
        "markdown",
        images,
    )
    assert r"\examimage{img/0000.png}" in markdown["titled"] and r"\examimage{img/0000.png}" in markdown["dq"]
    assert "passwd" not in markdown["remote"] and "image not available" in markdown["remote"]
    html = to_latex(
        {
            "single": "<p><img src='/media/a.png'></p>",
            "evil": "<img src='/etc/passwd'>",
            "bare": "<img src=/etc/hosts>",
        },
        "html",
        images,
    )
    assert r"\examimage{img/0000.png}" in html["single"]
    assert all("passwd" not in html[key] and "hosts" not in html[key] for key in ("evil", "bare"))


def test_image_commands_for_files_we_did_not_download_are_removed():
    assert "includegraphics" not in tidy(r"\includegraphics{/etc/passwd}")
    assert "examimage{img/1.png}" in tidy(r"\includegraphics[width=1cm]{img/1.png}", {"img/1.png"})


def test_pandoc_runs_sandboxed(monkeypatch):
    seen = []
    real = convert.subprocess.run
    monkeypatch.setattr(convert.subprocess, "run", lambda command, **kw: seen.append(command) or real(command, **kw))
    to_latex({"a": "x"}, "markdown")
    assert "--sandbox" in seen[0]


def test_html_case_studies_get_quiet_headings_and_boxed_tables():
    result = to_latex(
        {"panel": "<h2>Overview</h2><table><tr><th>Site</th></tr><tr><td>Berlin</td></tr></table>"}, "html"
    )["panel"]
    assert r"\minisec{Overview}" in result and r"\begin{tabular}" in result and "longtable" not in result


def test_code_blocks_wrap_and_figures_do_not_float():
    result = to_latex(
        {"code": "```\nlong code\n```", "figure": "![caption](/m.png)"}, "markdown", {"/m.png": "img/1.png"}
    )
    assert (
        r"\begin{codetext}" in result["code"] and "verbatim" not in result["code"] and "figure" not in result["figure"]
    )


def test_tabularize_moves_the_closing_rule():
    longtable = (
        "\\begin{longtable}[]{@{}l@{}}\n\\toprule\\noalign{}\nA \\\\\n\\midrule\\noalign{}\n"
        "\\endhead\n\\bottomrule\\noalign{}\n\\endlastfoot\nB \\\\\n\\end{longtable}"
    )
    result = tabularize(longtable)
    assert (
        "endhead" not in result
        and "endlastfoot" not in result
        and result.rstrip().endswith("\\bottomrule\n\\end{tabular}\\end{tablebox}".rstrip())
    )


def test_code_blocks_keep_indentation_and_escape_specials():
    result = to_latex({"code": "```\nif x:\n    print('50% & {done}')\n```"}, "markdown")["code"]
    assert "~~~~print" in result and r"50\%" in result and r"\{done\}" in result


def test_long_identifiers_get_break_opportunities_but_links_stay_intact():
    result = to_latex(
        {"x": "Needs `Microsoft.Storage/storageAccounts/listkeys/action` and [docs](https://learn.microsoft.com/a/b)"},
        "markdown",
    )["x"]
    assert r"Microsoft.\allowbreak{}Storage/\allowbreak{}" in result
    assert r"\href{https://learn.microsoft.com/a/b}{docs}" in result


def test_breakable_escape_only_touches_long_words():
    from app.latex import breakable_escape

    assert breakable_escape("short a_b") == r"short a\_b"
    assert (
        breakable_escape("constraints/storage.retentionPolicySeconds")
        == r"constraints/\allowbreak{}storage.\allowbreak{}retentionPolicySeconds"
    )


def test_dollar_signs_are_text_not_math():
    result = to_latex({"x": "Use {{$userId}} and {{$name}} here, it costs $5"}, "markdown")["x"]
    assert r"\(" not in result and r"\{\{\$userId\}\}" in result and r"\$5" in result


def test_underline_tags_become_underlined_text_with_balanced_braces():
    result = to_latex({"a": "x <u>under</u> y", "open": "x <u>open", "stray": "x </u> y"}, "markdown")
    assert r"\underline{under}" in result["a"]
    assert result["open"].count("{") == result["open"].count("}")
    assert "underline" not in result["stray"] and "</u>" not in result["stray"]
