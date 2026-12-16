from pathlib import Path
import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_research_pipeline_yaml_structure():
    wf_path = REPO_ROOT / ".github" / "workflows" / "research-agent-pipeline.yml"
    data = yaml.safe_load(wf_path.read_text(encoding="utf-8"))

    triggers = data.get("on") or data.get(True)
    assert "workflow_dispatch" in triggers
    inputs = triggers["workflow_dispatch"]["inputs"]
    assert len(inputs) <= 25
    assert {"paper_topic", "commit_outputs_to_repo", "auto_raise_issues"}.issubset(set(inputs.keys()))
    assert "generate_paper" in inputs["agent_mode"]["options"]

    jobs = data["jobs"]
    assert set(jobs.keys()) == {
        "initial-compile",
        "agent-orchestrator",
        "verify-compile",
        "publish-and-report",
    }
    assert data["permissions"]["issues"] == "write"


def test_searxng_settings_enables_json():
    sx_path = REPO_ROOT / "searxng" / "settings.yml"
    data = yaml.safe_load(sx_path.read_text(encoding="utf-8"))
    assert "json" in data["search"]["formats"]
    assert data["server"]["limiter"] is False
