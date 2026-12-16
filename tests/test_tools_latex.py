import pytest
from agent.tools import (
    _safe_path,
    apply_latex_patch,
    create_paper_scaffold,
    parse_latex_log,
    read_latex_window,
    upsert_latex_section,
)


def test_safe_path_blocks_traversal(sample_workspace):
    with pytest.raises(ValueError, match="Path escapes workspace"):
        _safe_path("../../etc/passwd")


def test_parse_latex_log_captures_runaway_and_fatal(sample_workspace):
    out = parse_latex_log.invoke({"log_path": "papers/demo/main.log"})
    assert "Runaway argument?" in out
    assert "! File ended while scanning use of \\textbf" in out


def test_apply_latex_patch_and_read_window(sample_workspace):
    win = read_latex_window.invoke({"file_path": "papers/demo/main.tex", "start_line": 1, "end_line": 5})
    assert "4: Hello \\textbf{world." in win

    res = apply_latex_patch.invoke(
        {
            "file_path": "papers/demo/main.tex",
            "old_snippet": "Hello \\textbf{world.",
            "new_snippet": "Hello \\textbf{world}.",
        }
    )
    assert "Successfully patched" in res


def test_create_paper_scaffold_and_upsert_section(sample_workspace):
    res = create_paper_scaffold.invoke(
        {
            "tex_path": "papers/generated/main.tex",
            "title": "Autonomous LaTeX Generation",
            "authors": "A. Researcher",
            "abstract": "We automate paper drafting.",
            "template_format": "IEEEtran",
        }
    )
    assert "Created compilable LaTeX scaffold" in res
    tex_path = sample_workspace / "papers" / "generated" / "main.tex"
    assert tex_path.exists()
    assert "\\documentclass[conference]{IEEEtran}" in tex_path.read_text(encoding="utf-8")

    # Replace existing section
    up = upsert_latex_section.invoke(
        {
            "file_path": "papers/generated/main.tex",
            "section_title": "Introduction",
            "section_body": "Small language models enable fast CI automation \\cite{ref2025}.",
        }
    )
    assert "Updated section 'Introduction'" in up
    assert "Small language models enable fast CI automation" in tex_path.read_text(encoding="utf-8")

    # Insert brand-new section before bibliography
    ins = upsert_latex_section.invoke(
        {
            "file_path": "papers/generated/main.tex",
            "section_title": "Limitations",
            "section_body": "CPU runners limit local model sizes.",
        }
    )
    assert "Inserted new section 'Limitations'" in ins
    final_tex = tex_path.read_text(encoding="utf-8")
    assert final_tex.index("\\section{Limitations}") < final_tex.index("\\bibliographystyle{plain}")
