# Research LaTeX Agent Pipeline (GitHub Actions + LangGraph + SearXNG)

Automated LaTeX compilation, SLM-assisted error repair, format conversion, citation verification, and literature discovery on free GitHub Actions runners.

## Architecture
1. **`initial-compile`**: Compiles the target LaTeX manuscript in an isolated TeX Live container and uploads `.log` / `.pdf` artifacts.
2. **`agent-orchestrator`**: Runs a mode-scoped **LangGraph** tool-calling agent powered by either local **Ollama** (`qwen2.5-coder:3b`, `qwen3:4b`) or an OpenAI-compatible API, paired with an ephemeral **SearXNG** Docker container and **OpenAlex / Crossref** academic APIs.
3. **`verify-compile`**: Re-compiles any agent-modified `.tex` or `.bib` files to guarantee valid PDF output.

## Running Unit & Integration Tests Locally
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
pytest -v
```

## Manual GitHub Actions Test Matrix (`workflow_dispatch`)
Open **Actions → Research LaTeX Agent Pipeline → Run workflow** and test each included fixture paper:

| Scenario | `paper_dir` | `agent_mode` | Additional Inputs | Expected Outcome |
| :--- | :--- | :--- | :--- | :--- |
| **1. Clean Baseline** | `papers/clean-paper` | `compile_only` | Default | Compiles PDF cleanly; skips agent jobs. |
| **2. SLM Auto-Fix** | `papers/sample-paper` | `fix_latex_only` | `model_name: qwen2.5-coder:3b` | Initial build fails on missing `}`; agent patches `main.tex`; `verify-compile` outputs verified PDF. |
| **3. Citation Audit** | `papers/broken-citations` | `validate_citations` | `enable_searxng: false` | Flags `fabricated2099quantum` as `UNVERIFIED` in Job Summary while verifying `vaswani2017attention`. |
| **4. Format Conversion** | `papers/format-convert-paper` | `format_convert` | `target_format: IEEEtran` | Patches preamble/layout for IEEE format and verifies compilation. |
| **5. Literature + SearXNG** | `papers/clean-paper` | `literature_review` | `enable_searxng: true`, `literature_query: "small language models latex"` | Searches OpenAlex + local SearXNG and appends verified BibTeX entries. |
