from unittest.mock import patch
from langchain_core.messages import AIMessage, HumanMessage

from agent.config import AgentConfig
from agent.graph import build_research_graph, extract_text_tool_calls, select_tools_for_mode


class FakeToolCallingLLM:
    def __init__(self, responses):
        self._responses = list(responses)

    def bind_tools(self, tools):
        return self

    def invoke(self, messages):
        if self._responses:
            return self._responses.pop(0)
        return AIMessage(content="Done.")


def test_extract_text_tool_calls_recovers_fenced_qwen_json():
    qwen_output = (
        "```json\n"
        '{"name": "parse_latex_log", "arguments": {"log_path": "papers/sample-paper/main.log"}}\n'
        "```"
    )
    calls = extract_text_tool_calls(qwen_output, {"parse_latex_log", "apply_latex_patch"})
    assert len(calls) == 1
    assert calls[0]["name"] == "parse_latex_log"
    assert calls[0]["args"] == {"log_path": "papers/sample-paper/main.log"}


def test_graph_executes_recovered_text_tool_calls_end_to_end(sample_workspace):
    # Reproduces the exact qwen2.5-coder:3b behavior from CI logs and verifies the fix!
    fake_llm = FakeToolCallingLLM(
        [
            AIMessage(
                content='```json\n{"name": "parse_latex_log", "arguments": {"log_path": "papers/demo/main.log"}}\n```'
            ),
            AIMessage(
                content='```json\n{"name": "apply_latex_patch", "arguments": {"file_path": "papers/demo/main.tex", "old_snippet": "Hello \\\\textbf{world.", "new_snippet": "Hello \\\\textbf{world}."}}\n```'
            ),
            AIMessage(content="Patched missing closing brace successfully."),
        ]
    )

    cfg = AgentConfig(agent_mode="fix_latex_only", max_agent_steps=6)
    with patch("agent.graph.build_llm", return_value=fake_llm):
        app = build_research_graph(cfg)
        result = app.invoke({"messages": [HumanMessage(content="Fix main.tex")], "steps": 0})

    assert result["steps"] == 3
    assert "Patched missing closing brace" in result["messages"][-1].content
    patched = (sample_workspace / "papers" / "demo" / "main.tex").read_text(encoding="utf-8")
    assert "Hello \\textbf{world}." in patched


def test_select_tools_for_generate_paper():
    tools = {t.name for t in select_tools_for_mode("generate_paper", True)}
    assert {"create_paper_scaffold", "upsert_latex_section", "searxng_web_search", "append_verified_bibtex"}.issubset(tools)
