import argparse
import shutil
from pathlib import Path

from agent.tools import extract_latex_errors_from_text


def assemble_build_records(
    paper_dir: str,
    artifacts_dir: str,
    initial_outcome: str,
    agent_outcome: str,
    final_outcome: str,
    mode: str,
    model: str,
    run_url: str,
) -> Path:
    """Restore agent-updated paper files and persist initial/final PDFs, logs, and summary into build-records/."""
    paper_path = Path(paper_dir)
    art_root = Path(artifacts_dir)
    records_dir = paper_path / "build-records"
    init_dir = records_dir / "initial"
    final_dir = records_dir / "final"
    init_dir.mkdir(parents=True, exist_ok=True)
    final_dir.mkdir(parents=True, exist_ok=True)

    # 1. Restore updated paper source files from agent-updated-paper artifact
    agent_art = art_root / "agent-updated-paper"
    if agent_art.exists():
        updated_paper_src = agent_art / paper_dir
        if updated_paper_src.exists():
            for src_file in updated_paper_src.rglob("*"):
                if src_file.is_file() and "build-records" not in src_file.parts:
                    rel = src_file.relative_to(updated_paper_src)
                    dest = paper_path / rel
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src_file, dest)
        agent_report = agent_art / "agent_report.md"
        if agent_report.exists():
            shutil.copy2(agent_report, records_dir / "agent_report.md")

    # 2. Record initial build outputs & extracted errors
    init_art = art_root / "initial-build-output"
    init_errors = "No initial log recorded."
    if init_art.exists():
        for fname in ["status.txt", "initial.log", "initial.pdf"]:
            src = init_art / fname
            if src.exists():
                shutil.copy2(src, init_dir / fname)
        init_log = init_dir / "initial.log"
        if init_log.exists():
            init_errors = extract_latex_errors_from_text(
                init_log.read_text(encoding="utf-8", errors="ignore")
            )
    (init_dir / "initial_errors.txt").write_text(init_errors + "\n", encoding="utf-8")

    # 3. Record final build outputs & extracted errors
    final_art = art_root / "final-build-output"
    final_errors = "No final log recorded."
    if final_art.exists():
        for fname in ["status.txt", "final.log", "final.pdf"]:
            src = final_art / fname
            if src.exists():
                shutil.copy2(src, final_dir / fname)
        final_log = final_dir / "final.log"
        if final_log.exists():
            final_errors = extract_latex_errors_from_text(
                final_log.read_text(encoding="utf-8", errors="ignore")
            )
    (final_dir / "final_errors.txt").write_text(final_errors + "\n", encoding="utf-8")

    init_pdf_note = "`build-records/initial/initial.pdf`" if (init_dir / "initial.pdf").exists() else "_None (failed)_"
    final_pdf_note = "`build-records/final/final.pdf`" if (final_dir / "final.pdf").exists() else "_None (failed)_"

    summary = (
        f"# LaTeX Pipeline Build Record\n\n"
        f"- **Paper:** `{paper_dir}`\n"
        f"- **Mode:** `{mode}` | **Model:** `{model}`\n"
        f"- **Workflow Run:** {run_url}\n\n"
        f"| Stage | Outcome | PDF Recorded | Error Log |\n"
        f"| :--- | :--- | :--- | :--- |\n"
        f"| **Initial Compile** | `{initial_outcome}` | {init_pdf_note} | `build-records/initial/initial_errors.txt` |\n"
        f"| **LangGraph Agent** | `{agent_outcome}` | — | `build-records/agent_report.md` |\n"
        f"| **Final Compile** | `{final_outcome}` | {final_pdf_note} | `build-records/final/final_errors.txt` |\n\n"
        f"## Initial Errors\n```text\n{init_errors}\n```\n\n"
        f"## Final Errors\n```text\n{final_errors}\n```\n"
    )
    summary_path = records_dir / "build_summary.md"
    summary_path.write_text(summary, encoding="utf-8")
    return summary_path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--paper-dir", required=True)
    parser.add_argument("--artifacts-dir", default="_artifacts")
    parser.add_argument("--initial-outcome", default="unknown")
    parser.add_argument("--agent-outcome", default="unknown")
    parser.add_argument("--final-outcome", default="unknown")
    parser.add_argument("--mode", default="full_pipeline")
    parser.add_argument("--model", default="qwen2.5-coder:3b")
    parser.add_argument("--run-url", default="")
    args = parser.parse_args()

    out = assemble_build_records(
        paper_dir=args.paper_dir,
        artifacts_dir=args.artifacts_dir,
        initial_outcome=args.initial_outcome,
        agent_outcome=args.agent_outcome,
        final_outcome=args.final_outcome,
        mode=args.mode,
        model=args.model,
        run_url=args.run_url,
    )
    print(f"Wrote build summary to {out}")


if __name__ == "__main__":
    main()
