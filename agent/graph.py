from typing import Annotated, TypedDict

from langchain_core.messages import AnyMessage, SystemMessage
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode

from agent.config import AgentConfig, build_llm
from agent.tools import (
    append_verified_bibtex,
    apply_latex_patch,
    parse_latex_log,
    read_latex_window,
    search_openalex_papers,
    searxng_web_search,
    verify_bibtex_file,
)


class AgentState(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]
    steps: int


def select_tools_for_mode(mode: str, searxng_enabled: bool):
    latex_tools = [parse_latex_log, read_latex_window, apply_latex_patch]
    lit_tools = [search_openalex_papers, verify_bibtex_file, append_verified_bibtex]
    if searxng_enabled:
        lit_tools.append(searxng_web_search)

    if mode == "fix_latex_only":
        return latex_tools
    if mode == "format_convert":
        return [read_latex_window, apply_latex_patch]
    if mode == "validate_citations":
        return [verify_bibtex_file, read_latex_window]
    if mode == "literature_review":
        return lit_tools
    return latex_tools + lit_tools


def build_research_graph(cfg: AgentConfig):
    tools = select_tools_for_mode(cfg.agent_mode, bool(cfg.searxng_url))
    llm = build_llm(cfg).bind_tools(tools)

    system_prompt = (
        "You are an autonomous LaTeX and academic research CI/CD agent.\n"
        "Rules:\n"
        "1. Always inspect files or logs with tools before proposing or applying edits.\n"
        "2. Use apply_latex_patch with exact snippets—never overwrite whole files blindly.\n"
        "3. Never fabricate BibTeX entries. Always use search_openalex_papers + append_verified_bibtex.\n"
        "4. End with a concise Markdown report summarizing every tool action, fix, and citation check."
    )

    def agent_node(state: AgentState):
        msgs = [SystemMessage(content=system_prompt)] + state["messages"]
        response = llm.invoke(msgs)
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
