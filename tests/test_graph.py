from unittest.mock import patch
from langchain_core.messages import AIMessage, HumanMessage

from agent.config import AgentConfig
from agent.graph import build_research_graph, select_tools_for_mode


class FakeToolCallingLLM:
    """Deterministic mock LLM that returns a scripted sequence of AIMessages."""

    def __init__(self, responses):
        self._responses = list(responses)
        self.bound_tools = []

    def bind_tools(self, tools):
        self.bound_tools = tools
        return self

    def invoke(self, messages):
        if self._responses:
            return self._responses.pop(0)
        return AIMessage(content="Fallback completion.")


def test_select_tools_for_every_mode():
    fix_names = {t.name for t in select_tools_for_mode("fix_latex_only", True)}
    assert fix_names == {"parse_latex_log", "read_latex_window", "apply_latex_patch"}

    fmt_names = {t.name for t in select_tools_for_mode("format_convert", True)}
    assert fmt_names == {"read_latex_window", "apply_latex_patch"}

    val_names = {t.name for t in select_tools_for_mode("validate_citations", True)}
    assert val_names == {"verify_bibtex_file", "read_latex_window"}

    lit_with_sx = {t.name for t in select_tools_for_mode("literature_review", True)}
    assert lit_with_sx == {
        "search_openalex_papers",
        "verify_bibtex_file",
        "append_verified_bibtex",
        "searxng_web_search",
    }

    lit_no_sx = {t.name for t in select_tools_for_mode("literature_review", False)}
    assert "searxng_web_search" not in lit_no_sx

    full_names = {t.name for t in select_tools_for_mode("full_pipeline", True)}
    assert len(full_names) == 7


def test_graph_executes_tool_call_and_patches_file(sample_workspace):
    fake_llm = FakeToolCallingLLM(
        [
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "parse_latex_log",
                        "args": {"log_path": "papers/demo/main.log"},
                        "id": "call_1",
                    }
                ],
            ),
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "apply_latex_patch",
                        "args": {
                            "file_path": "papers/demo/main.tex",
                            "old_snippet": "Hello \\textbf{world.",
                            "new_snippet": "Hello \\textbf{world}.",
                        },
                        "id": "call_2",
                    }
                ],
            ),
            AIMessage(content="Fixed missing closing brace in papers/demo/main.tex."),
        ]
    )

    cfg = AgentConfig(agent_mode="fix_latex_only", max_agent_steps=6)
    with patch("agent.graph.build_llm", return_value=fake_llm):
        app = build_research_graph(cfg)
        result = app.invoke({"messages": [HumanMessage(content="Fix the paper")], "steps": 0})

    assert result["steps"] == 3
    assert "Fixed missing closing brace" in result["messages"][-1].content
    patched_tex = (sample_workspace / "papers" / "demo" / "main.tex").read_text(encoding="utf-8")
    assert "Hello \\textbf{world}." in patched_tex


def test_graph_enforces_max_agent_steps_cap(sample_workspace):
    # Script an infinite loop of tool calls to verify max_agent_steps stops execution cleanly.
    loop_call = AIMessage(
        content="",
        tool_calls=[
            {
                "name": "parse_latex_log",
                "args": {"log_path": "papers/demo/main.log"},
                "id": "call_loop",
            }
        ],
    )
    fake_llm = FakeToolCallingLLM([loop_call, loop_call, loop_call, loop_call])
    cfg = AgentConfig(agent_mode="fix_latex_only", max_agent_steps=2)

    with patch("agent.graph.build_llm", return_value=fake_llm):
        app = build_research_graph(cfg)
        result = app.invoke({"messages": [HumanMessage(content="Loop test")], "steps": 0})

    assert result["steps"] == 2
