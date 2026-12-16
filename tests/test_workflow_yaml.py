from pathlib import Path
import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_research_pipeline_yaml_structure():
    wf_path = REPO_ROOT / ".github" / "workflows" / "research-agent-pipeline.yml"
    data = yaml.safe_load(wf_path.read_text(encoding="utf-8"))

    # PyYAML parses bare `on:` as boolean True
    triggers = data.get("on") or data.get(True)
    assert "workflow_dispatch" in triggers

    inputs = triggers["workflow_dispatch"]["inputs"]
    expected_inputs = {
        "paper_dir",
        "root_file",
        "bib_file",
        "latex_engine",
        "texlive_version",
        "agent_mode",
        "target_format",
        "literature_query",
        "custom_instructions",
        "enable_searxng",
        "llm_provider",
        "model_name",
        "max_agent_steps",
        "auto_create_pr",
    }
    assert expected_inputs.issubset(set(inputs.keys()))
    assert len(inputs) <= 25  # GitHub Actions workflow_dispatch hard limit

    jobs = data["jobs"]
    assert set(jobs.keys()) == {"initial-compile", "agent-orchestrator", "verify-compile"}
    assert jobs["agent-orchestrator"]["needs"] == "initial-compile"
    assert jobs["verify-compile"]["needs"] == "agent-orchestrator"


def test_ci_tests_yaml_is_valid():
    wf_path = REPO_ROOT / ".github" / "workflows" / "ci-tests.yml"
    data = yaml.safe_load(wf_path.read_text(encoding="utf-8"))
    assert "pytest" in data["jobs"]


def test_searxng_settings_enables_json():
    sx_path = REPO_ROOT / "searxng" / "settings.yml"
    data = yaml.safe_load(sx_path.read_text(encoding="utf-8"))
    assert "json" in data["search"]["formats"]
    assert data["server"]["limiter"] is False
