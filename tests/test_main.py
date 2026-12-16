from pathlib import Path
from unittest.mock import MagicMock, patch
from langchain_core.messages import AIMessage

from agent.config import AgentConfig
from agent.main import build_task_prompt, main


def test_build_task_prompt_includes_all_optional_fields():
    cfg = AgentConfig(
        paper_dir="papers/format-convert-paper",
        root_file="main.tex",
        bib_file="references.bib",
        agent_mode="full_pipeline",
        target_format="IEEEtran",
        literature_query="small language models latex",
        custom_instructions="Keep abstract under 150 words.",
        initial_compile_outcome="failure",
    )
    prompt = build_task_prompt(cfg)
    assert "Mode: full_pipeline" in prompt
    assert "Target LaTeX file: papers/format-convert-paper/main.tex" in prompt
    assert "LaTeX log file: papers/format-convert-paper/main.log" in prompt
    assert "Target journal format: IEEEtran" in prompt
    assert "Literature / web search query: small language models latex" in prompt
    assert "Custom user instructions: Keep abstract under 150 words." in prompt


def test_build_task_prompt_omits_unset_optional_fields():
    cfg = AgentConfig(
        agent_mode="fix_latex_only",
        target_format="none",
        literature_query="",
        custom_instructions="",
    )
    prompt = build_task_prompt(cfg)
    assert "Target journal format:" not in prompt
    assert "Literature / web search query:" not in prompt
    assert "Custom user instructions:" not in prompt


def test_main_writes_agent_report(sample_workspace, monkeypatch):
    monkeypatch.setenv("AGENT_MODE", "validate_citations")
    monkeypatch.setenv("MODEL_NAME", "qwen2.5-coder:3b")
    monkeypatch.setenv("MAX_AGENT_STEPS", "5")

    fake_app = MagicMock()
    fake_app.invoke.return_value = {
        "messages": [AIMessage(content="All citations verified cleanly.")],
        "steps": 2,
    }

    with patch("agent.main.build_research_graph", return_value=fake_app):
        main()

    report_path = Path("agent_report.md")
    assert report_path.exists()
    content = report_path.read_text(encoding="utf-8")
    assert "# Research Agent Run Report" in content
    assert "`validate_citations`" in content
    assert "`2 / 5`" in content
    assert "All citations verified cleanly." in content
