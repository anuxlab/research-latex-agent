from pathlib import Path
from langchain_core.messages import HumanMessage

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
    if cfg.target_format != "none":
        lines.append(f"Target journal format: {cfg.target_format}")
    if cfg.literature_query:
        lines.append(f"Literature / web search query: {cfg.literature_query}")
    if cfg.custom_instructions:
        lines.append(f"Custom user instructions: {cfg.custom_instructions}")

    lines.append(
        "\nExecute the requested tasks step-by-step using your tools, then write a clear Markdown summary."
    )
    return "\n".join(lines)


def main():
    cfg = AgentConfig()
    app = build_research_graph(cfg)
    task = build_task_prompt(cfg)

    result = app.invoke(
        {"messages": [HumanMessage(content=task)], "steps": 0},
        config={"recursion_limit": cfg.max_agent_steps * 2 + 4},
    )

    final_content = result["messages"][-1].content
    report = (
        f"# Research Agent Run Report\n\n"
        f"- **Mode:** `{cfg.agent_mode}`\n"
        f"- **Model:** `{cfg.model_name}` (`{cfg.llm_provider}`)\n"
        f"- **Initial Compile:** `{cfg.initial_compile_outcome}`\n"
        f"- **Steps Used:** `{result['steps']} / {cfg.max_agent_steps}`\n\n"
        f"---\n\n{final_content}\n"
    )
    Path("agent_report.md").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
