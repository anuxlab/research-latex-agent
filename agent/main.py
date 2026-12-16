from pathlib import Path
from langchain_core.messages import HumanMessage, ToolMessage

from agent.config import AgentConfig
from agent.graph import build_research_graph


def build_task_prompt(cfg: AgentConfig) -> str:
    tex_path = f"{cfg.paper_dir}/{cfg.root_file}"
    log_path = f"{cfg.paper_dir}/{Path(cfg.root_file).stem}.log"
    bib_path = f"{cfg.paper_dir}/{cfg.bib_file}"

    lines = [
        f"Mode: {cfg.agent_mode}",
        f"Target LaTeX file: {tex_path}",
        f"LaTeX log file: {log_path}",
        f"BibTeX file: {bib_path}",
        f"Initial compile status: {cfg.initial_compile_outcome}",
    ]
    if cfg.paper_topic:
        lines.append(f"Paper title/topic: {cfg.paper_topic}")
    if cfg.target_format != "none":
        lines.append(f"Target journal format: {cfg.target_format}")
    if cfg.literature_query:
        lines.append(f"Literature / web search query: {cfg.literature_query}")
    if cfg.custom_instructions:
        lines.append(f"Custom user instructions: {cfg.custom_instructions}")

    if cfg.agent_mode == "generate_paper":
        lines.append(
            "\nWorkflow for generate_paper: "
            "(1) If the target LaTeX file does not exist, call create_paper_scaffold. "
            "(2) Search OpenAlex (and SearXNG if enabled) for the topic/query and append 2-4 verified BibTeX entries. "
            "(3) Populate Introduction, Related Work (citing appended keys), Methodology, Experiments and Discussion, and Conclusion via upsert_latex_section."
        )
    elif cfg.agent_mode == "fix_latex_only":
        lines.append(
            "\nWorkflow for fix_latex_only: "
            "(1) Call parse_latex_log on the log file. "
            "(2) Call read_latex_window around the failing lines. "
            "(3) Fix the error with apply_latex_patch."
        )
    else:
        lines.append(
            "\nExecute the requested tasks step-by-step using your tools, then write a clear Markdown summary."
        )
    return "\n".join(lines)


def summarize_tool_trace(messages: list) -> str:
    tool_lines = []
    for msg in messages:
        if isinstance(msg, ToolMessage):
            preview = str(msg.content).replace("\n", " ")[:180]
            tool_lines.append(f"- `{msg.name}`: {preview}")
    if not tool_lines:
        return "_No tools were executed._"
    return "\n".join(tool_lines)


def main():
    cfg = AgentConfig()
    app = build_research_graph(cfg)
    task = build_task_prompt(cfg)

    result = app.invoke(
        {"messages": [HumanMessage(content=task)], "steps": 0},
        config={"recursion_limit": cfg.max_agent_steps * 2 + 4},
    )

    final_content = result["messages"][-1].content or "_Agent reached max steps before writing a final summary._"
    trace_md = summarize_tool_trace(result["messages"])
    report = (
        f"# Research Agent Run Report\n\n"
        f"- **Mode:** `{cfg.agent_mode}`\n"
        f"- **Model:** `{cfg.model_name}` (`{cfg.llm_provider}`)\n"
        f"- **Initial Compile:** `{cfg.initial_compile_outcome}`\n"
        f"- **Steps Used:** `{result['steps']} / {cfg.max_agent_steps}`\n\n"
        f"## Tool Execution Trace\n\n{trace_md}\n\n"
        f"---\n\n## Agent Summary\n\n{final_content}\n"
    )
    Path("agent_report.md").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
