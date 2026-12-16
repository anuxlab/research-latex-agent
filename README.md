# Research LaTeX Agent Pipeline v2 (GitHub Actions + LangGraph + SearXNG)

End-to-end automated LaTeX paper drafting, error repair, web/literature search, citation verification, build-record committing, and deduplicated GitHub Issue tracking on free GitHub Actions runners.

## What's New in v2
- **Fixed Small-Model Tool Calling (`qwen2.5-coder:3b`):** Added a fallback JSON tool-call extractor in `agent/graph.py` so local Ollama models that emit tool calls inside Markdown ` ```json ` blocks execute tools reliably.
- **Full Research Paper Authoring (`generate_paper` mode):** Added `create_paper_scaffold`, `upsert_latex_section`, and `fetch_webpage_text` alongside OpenAlex + SearXNG + verified BibTeX appending.
- **Repo-Committed Build Records (`build-records/`):** Records `initial/initial.pdf`, `initial/initial_errors.txt`, `final/final.pdf`, `final/final_errors.txt`, `agent_report.md`, and `build_summary.md` directly inside `<paper_dir>/build-records/` and commits them back to the repository.
- **Deduplicated GitHub Issue Tracking (`agent/issue_tracker.py`):** Fingerprints errors so duplicate issues are never opened—recurring errors comment on the existing open issue, and resolved errors automatically close the issue once `verify-compile` succeeds.

## Manual GitHub Actions Test Matrix (`workflow_dispatch`)
| Scenario | `paper_dir` | `agent_mode` | Key Inputs |
| :--- | :--- | :--- | :--- |
| **1. Fix Broken LaTeX + Commit PDF** | `papers/sample-paper` | `fix_latex_only` | `commit_outputs_to_repo: true`, `auto_raise_issues: true` |
| **2. Generate Complete New Paper** | `papers/auto-generated-paper` | `generate_paper` | `paper_topic: "Small Language Models for Automated Scientific Publishing"`, `literature_query: "small language models scientific writing"`, `target_format: IEEEtran` |
| **3. Citation Audit** | `papers/broken-citations` | `validate_citations` | `enable_searxng: false` |
| **4. Format Conversion** | `papers/format-convert-paper` | `format_convert` | `target_format: IEEEtran` |
