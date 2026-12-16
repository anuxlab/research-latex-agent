import json
import re
import uuid
from typing import Annotated, TypedDict

from langchain_core.messages import AIMessage, AnyMessage, SystemMessage
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode

from agent.config import AgentConfig, build_llm
from agent.tools import (
    append_verified_bibtex,
    apply_latex_patch,
    create_paper_scaffold,
    fetch_webpage_text,
    parse_latex_log,
    read_latex_window,
    search_openalex_papers,
    searxng_web_search,
    upsert_latex_section,
    verify_bibtex_file,
)


class AgentState(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]
    steps: int


def extract_text_tool_calls(content: str, valid_tool_names: set[str]) -> list[dict]:
    """Fallback parser for small local models (e.g., qwen2.5-coder:3b) that emit JSON tool calls in text."""
    if not content or not isinstance(content, str):
        return []

    candidates = re.findall(r"```(?:json)?\s*(\{.*?\}|\[.*?\])\s*```", content, re.DOTALL)
    if not candidates:
        stripped = content.strip()
        if stripped.startswith(("{", "[")) and stripped.endswith(("}", "]")):
            candidates = [stripped]

    parsed_calls: list[dict] = []
    for raw in candidates:
        try:
            obj = json.loads(raw)
        except json.JSONDecodeError:
            continue

        items = obj if isinstance(obj, list) else [obj]
        for item in items:
            if not isinstance(item, dict):
                continue
            name = item.get("name")
            args = item.get("arguments") if "arguments" in item else item.get("args")
            if name in valid_tool_names and isinstance(args, dict):
                parsed_calls.append(
                    {
                        "name": name,
                        "args": args,
                        "id": f"text_call_{uuid.uuid4().hex[:8]}",
                        "type": "tool_call",
                    }
                )
    return parsed_calls


def select_tools_for_mode(mode: str, searxng_enabled: bool):
    latex_tools = [parse_latex_log, read_latex_window, apply_latex_patch]
    author_tools = [create_paper_scaffold, upsert_latex_section]
    lit_tools = [search_openalex_papers, verify_bibtex_file, append_verified_bibtex]
    if searxng_enabled:
        lit_tools.extend([searxng_web_search, fetch_webpage_text])

    if mode == "fix_latex_only":
        return latex_tools
    if mode == "format_convert":
        return [read_latex_window, apply_latex_patch, upsert_latex_section]
    if mode == "validate_citations":
        return [verify_bibtex_file, read_latex_window]
    if mode == "literature_review":
        return lit_tools + [upsert_latex_section, read_latex_window]
    if mode == "generate_paper":
        return author_tools + latex_tools + lit_tools
    return latex_tools + author_tools + lit_tools


def build_research_graph(cfg: AgentConfig):
    tools = select_tools_for_mode(cfg.agent_mode, bool(cfg.searxng_url))
    valid_tool_names = {t.name for t in tools}
    llm = build_llm(cfg).bind_tools(tools)

    system_prompt = (
        "You are an autonomous LaTeX and academic research CI/CD agent.\n"
        "You can fix LaTeX errors, search scholarly literature (OpenAlex) and the web (SearXNG), "
        "append verified BibTeX entries, and draft or update full LaTeX paper sections.\n"
        "Rules:\n"
        "1. Always inspect existing logs/files with tools before patching.\n"
        "2. Use apply_latex_patch for targeted fixes and upsert_latex_section for drafting/updating full sections.\n"
        "3. Never fabricate BibTeX entries. Always call search_openalex_papers + append_verified_bibtex first, "
        "then cite the returned cite_key using \\cite{key}.\n"
        "4. After all required edits and checks are complete, stop calling tools and write a clear Markdown report."
    )

    def agent_node(state: AgentState):
        msgs = [SystemMessage(content=system_prompt)] + state["messages"]
        response = llm.invoke(msgs)

        # Normalize plain-text JSON tool calls emitted by small Ollama models
        if not getattr(response, "tool_calls", None):
            recovered = extract_text_tool_calls(getattr(response, "content", ""), valid_tool_names)
            if recovered:
                response = AIMessage(content="", tool_calls=recovered)

        return {"messages": [response], "steps": state["steps"] + 1}

    def route_next(state: AgentState):
        last_msg = state["messages"][-1]
        if state["steps"] >= cfg.max_agent_steps:
            return END
        if getattr(last_msg, "tool_calls", None):
            return "tools"
        return END

    graph = StateGraph(AgentState)
    graph.add_node("agent", agent_node)
    graph.add_node("tools", ToolNode(tools))

    graph.add_edge(START, "agent")
    graph.add_conditional_edges("agent", route_next, {"tools": "tools", END: END})
    graph.add_edge("tools", "agent")

    return graph.compile()
