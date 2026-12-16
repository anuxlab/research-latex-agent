import pytest
from agent.tools import (
    _safe_path,
    apply_latex_patch,
    parse_latex_log,
    read_latex_window,
)


def test_safe_path_blocks_traversal(sample_workspace):
    with pytest.raises(ValueError, match="Path escapes workspace"):
        _safe_path("../../etc/passwd")


def test_safe_path_allows_valid_relative(sample_workspace):
    resolved = _safe_path("papers/demo/main.tex")
    assert resolved == (sample_workspace / "papers" / "demo" / "main.tex").resolve()


def test_parse_latex_log_extracts_errors(sample_workspace):
    out = parse_latex_log.invoke({"log_path": "papers/demo/main.log"})
    assert "! Emergency stop." in out
    assert "l.3 Hello" in out


def test_parse_latex_log_clean_file(sample_workspace):
    clean_log = sample_workspace / "papers" / "demo" / "clean.log"
    clean_log.write_text("Output written on main.pdf (2 pages).\n", encoding="utf-8")
    out = parse_latex_log.invoke({"log_path": "papers/demo/clean.log"})
    assert "No fatal LaTeX errors" in out


def test_parse_latex_log_missing_file(sample_workspace):
    out = parse_latex_log.invoke({"log_path": "papers/demo/missing.log"})
    assert "Log file not found" in out


def test_read_latex_window_returns_numbered_lines(sample_workspace):
    out = read_latex_window.invoke(
        {"file_path": "papers/demo/main.tex", "start_line": 2, "end_line": 3}
    )
    assert "Showing lines 2-3 of 4:" in out
    assert "2: \\begin{document}" in out
    assert "3: Hello \\textbf{world." in out


def test_read_latex_window_handles_missing_and_empty(sample_workspace):
    missing = read_latex_window.invoke({"file_path": "papers/demo/nope.tex"})
    assert "File not found" in missing

    empty_file = sample_workspace / "papers" / "demo" / "empty.tex"
    empty_file.write_text("", encoding="utf-8")
    empty_out = read_latex_window.invoke({"file_path": "papers/demo/empty.tex"})
    assert "is empty" in empty_out


def test_apply_latex_patch_success(sample_workspace):
    res = apply_latex_patch.invoke(
        {
            "file_path": "papers/demo/main.tex",
            "old_snippet": "Hello \\textbf{world.",
            "new_snippet": "Hello \\textbf{world}.",
        }
    )
    assert "Successfully patched" in res
    updated = (sample_workspace / "papers" / "demo" / "main.tex").read_text(encoding="utf-8")
    assert "Hello \\textbf{world}." in updated


def test_apply_latex_patch_rejects_missing_snippet(sample_workspace):
    res = apply_latex_patch.invoke(
        {
            "file_path": "papers/demo/main.tex",
            "old_snippet": "NONEXISTENT SNIPPET",
            "new_snippet": "REPLACEMENT",
        }
    )
    assert "not found verbatim" in res


def test_apply_latex_patch_rejects_ambiguous_snippet(sample_workspace):
    dup_file = sample_workspace / "papers" / "demo" / "dup.tex"
    dup_file.write_text("foo\nbar\nfoo\n", encoding="utf-8")
    res = apply_latex_patch.invoke(
        {
            "file_path": "papers/demo/dup.tex",
            "old_snippet": "foo",
            "new_snippet": "baz",
        }
    )
    assert "matched 2 times" in res
