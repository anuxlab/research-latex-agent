import os
from dataclasses import dataclass, field
from langchain_ollama import ChatOllama
from langchain_openai import ChatOpenAI


@dataclass
class AgentConfig:
    paper_dir: str = field(default_factory=lambda: os.getenv("PAPER_DIR", "papers/sample-paper"))
    root_file: str = field(default_factory=lambda: os.getenv("ROOT_FILE", "main.tex"))
    bib_file: str = field(default_factory=lambda: os.getenv("BIB_FILE", "references.bib"))
    agent_mode: str = field(default_factory=lambda: os.getenv("AGENT_MODE", "full_pipeline"))
    paper_topic: str = field(default_factory=lambda: os.getenv("PAPER_TOPIC", ""))
    target_format: str = field(default_factory=lambda: os.getenv("TARGET_FORMAT", "none"))
    literature_query: str = field(default_factory=lambda: os.getenv("LITERATURE_QUERY", ""))
    custom_instructions: str = field(default_factory=lambda: os.getenv("CUSTOM_INSTRUCTIONS", ""))
    initial_compile_outcome: str = field(default_factory=lambda: os.getenv("INITIAL_COMPILE_OUTCOME", "unknown"))
    llm_provider: str = field(default_factory=lambda: os.getenv("LLM_PROVIDER", "ollama_local"))
    model_name: str = field(default_factory=lambda: os.getenv("MODEL_NAME", "qwen2.5-coder:3b"))
    max_agent_steps: int = field(default_factory=lambda: int(os.getenv("MAX_AGENT_STEPS", "10")))
    searxng_url: str = field(default_factory=lambda: os.getenv("SEARXNG_URL", ""))


def build_llm(cfg: AgentConfig):
    if cfg.llm_provider == "openai_compatible_api":
        return ChatOpenAI(
            model=cfg.model_name,
            temperature=0.15,
            api_key=os.getenv("OPENAI_API_KEY"),
            base_url=os.getenv("OPENAI_BASE_URL") or None,
        )
    return ChatOllama(
        model=cfg.model_name,
        temperature=0.15,
        num_ctx=8192,
    )
