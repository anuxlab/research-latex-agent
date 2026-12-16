from unittest.mock import MagicMock, patch
from agent.config import AgentConfig, build_llm


def test_agent_config_defaults(monkeypatch):
    for key in [
        "PAPER_DIR",
        "ROOT_FILE",
        "BIB_FILE",
        "AGENT_MODE",
        "TARGET_FORMAT",
        "LITERATURE_QUERY",
        "CUSTOM_INSTRUCTIONS",
        "INITIAL_COMPILE_OUTCOME",
        "LLM_PROVIDER",
        "MODEL_NAME",
        "MAX_AGENT_STEPS",
        "SEARXNG_URL",
    ]:
        monkeypatch.delenv(key, raising=False)

    cfg = AgentConfig()
    assert cfg.paper_dir == "papers/sample-paper"
    assert cfg.root_file == "main.tex"
    assert cfg.bib_file == "references.bib"
    assert cfg.agent_mode == "full_pipeline"
    assert cfg.target_format == "none"
    assert cfg.llm_provider == "ollama_local"
    assert cfg.model_name == "qwen2.5-coder:3b"
    assert cfg.max_agent_steps == 8
    assert cfg.searxng_url == ""


def test_agent_config_reads_env_vars(monkeypatch):
    monkeypatch.setenv("PAPER_DIR", "papers/clean-paper")
    monkeypatch.setenv("AGENT_MODE", "literature_review")
    monkeypatch.setenv("TARGET_FORMAT", "IEEEtran")
    monkeypatch.setenv("MAX_AGENT_STEPS", "12")
    monkeypatch.setenv("SEARXNG_URL", "http://localhost:8080/search")

    cfg = AgentConfig()
    assert cfg.paper_dir == "papers/clean-paper"
    assert cfg.agent_mode == "literature_review"
    assert cfg.target_format == "IEEEtran"
    assert cfg.max_agent_steps == 12
    assert cfg.searxng_url == "http://localhost:8080/search"


def test_build_llm_ollama_local():
    cfg = AgentConfig(llm_provider="ollama_local", model_name="qwen3:4b")
    with patch("agent.config.ChatOllama") as mock_ollama:
        mock_ollama.return_value = MagicMock(name="ollama_instance")
        llm = build_llm(cfg)
        mock_ollama.assert_called_once_with(
            model="qwen3:4b",
            temperature=0.1,
            num_ctx=8192,
        )
        assert llm is mock_ollama.return_value


def test_build_llm_openai_compatible(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-key")
    monkeypatch.setenv("OPENAI_BASE_URL", "https://api.example.com/v1")
    cfg = AgentConfig(llm_provider="openai_compatible_api", model_name="gpt-4o-mini")

    with patch("agent.config.ChatOpenAI") as mock_openai:
        mock_openai.return_value = MagicMock(name="openai_instance")
        llm = build_llm(cfg)
        mock_openai.assert_called_once_with(
            model="gpt-4o-mini",
            temperature=0.1,
            api_key="sk-test-key",
            base_url="https://api.example.com/v1",
        )
        assert llm is mock_openai.return_value
