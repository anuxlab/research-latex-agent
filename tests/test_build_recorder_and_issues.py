from pathlib import Path
from unittest.mock import MagicMock, patch

from agent.build_recorder import assemble_build_records
from agent.issue_tracker import (
    compute_error_fingerprint,
    normalize_error_signature,
    sync_pipeline_issue,
)


def test_assemble_build_records_persists_initial_and_final_outputs(sample_workspace):
    art = sample_workspace / "_artifacts"
    (art / "initial-build-output").mkdir(parents=True)
    (art / "final-build-output").mkdir(parents=True)
    (art / "agent-updated-paper" / "papers" / "demo").mkdir(parents=True)

    (art / "initial-build-output" / "initial.log").write_text("! Undefined control sequence.\nl.12 \\foo", encoding="utf-8")
    (art / "final-build-output" / "final.log").write_text("Output written on main.pdf (1 page).", encoding="utf-8")
    (art / "final-build-output" / "final.pdf").write_bytes(b"%PDF-1.4 fake pdf")
    (art / "agent-updated-paper" / "agent_report.md").write_text("# Report\nFixed!", encoding="utf-8")

    summary_path = assemble_build_records(
        paper_dir="papers/demo",
        artifacts_dir=str(art),
        initial_outcome="failure",
        agent_outcome="success",
        final_outcome="success",
        mode="fix_latex_only",
        model="qwen2.5-coder:3b",
        run_url="https://github.com/org/repo/actions/runs/1",
    )

    assert summary_path.exists()
    assert (sample_workspace / "papers/demo/build-records/initial/initial_errors.txt").exists()
    assert (sample_workspace / "papers/demo/build-records/final/final.pdf").exists()
    summary = summary_path.read_text(encoding="utf-8")
    assert "! Undefined control sequence." in summary
    assert "`build-records/final/final.pdf`" in summary


def test_error_fingerprint_normalizes_line_numbers():
    fp1 = compute_error_fingerprint("papers/demo", "final-compile", "! Missing $ inserted.\nl.14 x_1")
    fp2 = compute_error_fingerprint("papers/demo", "final-compile", "! Missing $ inserted.\nl.88 x_1")
    assert fp1 == fp2
    assert normalize_error_signature("l.42 error") == "l.<n> error"


def test_issue_tracker_creates_then_deduplicates_then_closes(sample_workspace):
    rec = sample_workspace / "papers/demo/build-records"
    (rec / "final").mkdir(parents=True)
    (rec / "initial").mkdir(parents=True)
    err_text = "! File ended while scanning use of \\textbf ."
    (rec / "final/final_errors.txt").write_text(err_text, encoding="utf-8")

    fp = compute_error_fingerprint("papers/demo", "final-compile", err_text)

    # 1. No existing open issue -> creates a new one
    empty_list = MagicMock()
    empty_list.json.return_value = []
    empty_list.raise_for_status.return_value = None

    created_resp = MagicMock()
    created_resp.json.return_value = {"number": 42}
    created_resp.raise_for_status.return_value = None

    with patch("agent.issue_tracker.requests.get", return_value=empty_list), patch(
        "agent.issue_tracker.requests.post", return_value=created_resp
    ):
        res1 = sync_pipeline_issue(
            repo="org/repo",
            token="tok",
            paper_dir="papers/demo",
            mode="fix_latex_only",
            model="qwen2.5-coder:3b",
            initial_outcome="failure",
            agent_outcome="success",
            final_outcome="failure",
            run_url="https://example.org/run/1",
            commit_sha="abcdef123456",
        )
        assert res1["action"] == "created_new"
        assert res1["issue_number"] == 42

    # 2. Matching open issue exists -> comments instead of creating a duplicate
    existing_list = MagicMock()
    existing_list.json.return_value = [
        {
            "number": 42,
            "body": f"<!-- error-fingerprint: {fp} -->\n<!-- paper-dir: papers/demo -->",
        }
    ]
    existing_list.raise_for_status.return_value = None

    with patch("agent.issue_tracker.requests.get", return_value=existing_list), patch(
        "agent.issue_tracker.requests.post", return_value=created_resp
    ):
        res2 = sync_pipeline_issue(
            repo="org/repo",
            token="tok",
            paper_dir="papers/demo",
            mode="fix_latex_only",
            model="qwen2.5-coder:3b",
            initial_outcome="failure",
            agent_outcome="success",
            final_outcome="failure",
            run_url="https://example.org/run/2",
            commit_sha="123456abcdef",
        )
        assert res2["action"] == "commented_existing"
        assert res2["issue_number"] == 42

    # 3. Final compile succeeds -> closes open issue for this paper
    with patch("agent.issue_tracker.requests.get", return_value=existing_list), patch(
        "agent.issue_tracker.requests.post", return_value=created_resp
    ), patch("agent.issue_tracker.requests.patch", return_value=created_resp):
        res3 = sync_pipeline_issue(
            repo="org/repo",
            token="tok",
            paper_dir="papers/demo",
            mode="fix_latex_only",
            model="qwen2.5-coder:3b",
            initial_outcome="failure",
            agent_outcome="success",
            final_outcome="success",
            run_url="https://example.org/run/3",
            commit_sha="999999abcdef",
        )
        assert res3["action"] == "closed_resolved"
        assert res3["issues"] == [42]
