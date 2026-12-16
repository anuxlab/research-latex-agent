from unittest.mock import MagicMock, patch
from agent.config import AgentConfig, build_llm


def test_agent_config_defaults(monkeypatch):
    for key in [
        "PAPER_DIR",
        "ROOT_FILE",
        "BIB_FILE",
        "AGENT_MODE",
        "PAPER_TOPIC",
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
    assert cfg.agent_mode == "full_pipeline"
    assert cfg.paper_topic == ""
    assert cfg.max_agent_steps == 10


def test_build_llm_providers(monkeypatch):
    cfg_local = AgentConfig(llm_provider="ollama_local", model_name="qwen3:4b")
    with patch("agent.config.ChatOllama") as mock_ollama:
        mock_ollama.return_value = MagicMock()
        build_llm(cfg_local)
        mock_ollama.assert_called_once_with(model="qwen3:4b", temperature=0.15, num_ctx=8192)

    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.setenv("OPENAI_BASE_URL", "https://api.example.com/v1")
    cfg_api = AgentConfig(llm_provider="openai_compatible_api", model_name="gpt-4o-mini")
    with patch("agent.config.ChatOpenAI") as mock_openai:
        mock_openai.return_value = MagicMock()
        build_llm(cfg_api)
        mock_openai.assert_called_once_with(
            model="gpt-4o-mini",
            temperature=0.15,
            api_key="sk-test",
            base_url="https://api.example.com/v1",
        )
