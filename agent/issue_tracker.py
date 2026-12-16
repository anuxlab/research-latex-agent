import hashlib
import os
import re
from pathlib import Path
from typing import Optional

import requests

LABEL_NAME = "latex-agent-error"


def normalize_error_signature(error_text: str) -> str:
    """Normalize variable line numbers, paths, and whitespace so identical error types share a fingerprint."""
    first_lines = [ln.strip() for ln in error_text.splitlines() if ln.strip()][:4]
    joined = " | ".join(first_lines)
    joined = re.sub(r"l\.\d+", "l.<N>", joined)
    joined = re.sub(r":\d+:", ":<N>:", joined)
    joined = re.sub(r"\s+", " ", joined).strip().lower()
    return joined or "unknown-error"


def compute_error_fingerprint(paper_dir: str, stage: str, error_text: str) -> str:
    sig = f"{paper_dir.strip().lower()}::{stage.strip().lower()}::{normalize_error_signature(error_text)}"
    return hashlib.sha256(sig.encode("utf-8")).hexdigest()[:16]


def _gh_headers(token: str) -> dict:
    return {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }


def ensure_label_exists(repo: str, token: str, label: str = LABEL_NAME) -> None:
    url = f"https://api.github.com/repos/{repo}/labels"
    requests.post(
        url,
        headers=_gh_headers(token),
        json={"name": label, "color": "d73a4a", "description": "Automated LaTeX pipeline error"},
        timeout=15,
    )


def find_similar_open_issue(
    repo: str, token: str, fingerprint: str, paper_dir: str
) -> Optional[dict]:
    """Return an existing open issue matching the fingerprint (or same paper_dir + error title)."""
    url = f"https://api.github.com/repos/{repo}/issues"
    resp = requests.get(
        url,
        headers=_gh_headers(token),
        params={"state": "open", "labels": LABEL_NAME, "per_page": 100},
        timeout=15,
    )
    resp.raise_for_status()
    marker = f"<!-- error-fingerprint: {fingerprint} -->"

    for issue in resp.json():
        if "pull_request" in issue:
            continue
        body = issue.get("body") or ""
        if marker in body:
            return issue
    return None


def close_resolved_issues_for_paper(repo: str, token: str, paper_dir: str, run_url: str) -> list[int]:
    """Close any open latex-agent-error issues for paper_dir when final compilation succeeds."""
    url = f"https://api.github.com/repos/{repo}/issues"
    resp = requests.get(
        url,
        headers=_gh_headers(token),
        params={"state": "open", "labels": LABEL_NAME, "per_page": 100},
        timeout=15,
    )
    resp.raise_for_status()
    closed = []
    paper_marker = f"<!-- paper-dir: {paper_dir} -->"
    for issue in resp.json():
        if "pull_request" in issue:
            continue
        if paper_marker in (issue.get("body") or ""):
            num = issue["number"]
            requests.post(
                f"https://api.github.com/repos/{repo}/issues/{num}/comments",
                headers=_gh_headers(token),
                json={
                    "body": (
                        f"Resolved automatically: final LaTeX compilation succeeded for `{paper_dir}`.\n"
                        f"- Workflow run: {run_url}"
                    )
                },
                timeout=15,
            )
            requests.patch(
                f"https://api.github.com/repos/{repo}/issues/{num}",
                headers=_gh_headers(token),
                json={"state": "closed"},
                timeout=15,
            )
            closed.append(num)
    return closed


def sync_pipeline_issue(
    repo: str,
    token: str,
    paper_dir: str,
    mode: str,
    model: str,
    initial_outcome: str,
    agent_outcome: str,
    final_outcome: str,
    run_url: str,
    commit_sha: str,
) -> dict:
    """Create a new issue, comment on an existing duplicate, or close resolved issues."""
    records_dir = Path(paper_dir) / "build-records"
    final_errors_path = records_dir / "final" / "final_errors.txt"
    init_errors_path = records_dir / "initial" / "initial_errors.txt"
    agent_report_path = records_dir / "agent_report.md"

    final_errors = final_errors_path.read_text(encoding="utf-8", errors="ignore").strip() if final_errors_path.exists() else ""
    init_errors = init_errors_path.read_text(encoding="utf-8", errors="ignore").strip() if init_errors_path.exists() else ""
    agent_excerpt = agent_report_path.read_text(encoding="utf-8", errors="ignore")[:1500] if agent_report_path.exists() else "_No agent report._"

    # If final compile succeeded and agent didn't fail, auto-close any open error issues for this paper.
    if final_outcome == "success" and agent_outcome != "failure":
        closed = close_resolved_issues_for_paper(repo, token, paper_dir, run_url)
        return {"action": "closed_resolved", "issues": closed}

    stage = "final-compile" if final_outcome == "failure" else "agent-orchestrator"
    primary_error = final_errors if (final_outcome == "failure" and final_errors) else init_errors
    fingerprint = compute_error_fingerprint(paper_dir, stage, primary_error)

    ensure_label_exists(repo, token, LABEL_NAME)
    existing = find_similar_open_issue(repo, token, fingerprint, paper_dir)

    if existing:
        issue_num = existing["number"]
        comment_body = (
            f"### Recurrence Detected (`{stage}`)\n\n"
            f"A similar error occurred again for `{paper_dir}` (fingerprint `{fingerprint}`).\n"
            f"- **Mode:** `{mode}` | **Model:** `{model}`\n"
            f"- **Initial / Agent / Final:** `{initial_outcome}` / `{agent_outcome}` / `{final_outcome}`\n"
            f"- **Commit:** `{commit_sha[:8]}`\n"
            f"- **Workflow Run:** {run_url}\n\n"
            f"#### Latest Error Output\n```text\n{primary_error[:1500]}\n```"
        )
        requests.post(
            f"https://api.github.com/repos/{repo}/issues/{issue_num}/comments",
            headers=_gh_headers(token),
            json={"body": comment_body},
            timeout=15,
        ).raise_for_status()
        return {"action": "commented_existing", "issue_number": issue_num, "fingerprint": fingerprint}

    title = f"[LaTeX Agent] {stage} failure in {paper_dir}"
    body = (
        f"<!-- error-fingerprint: {fingerprint} -->\n"
        f"<!-- paper-dir: {paper_dir} -->\n\n"
        f"## Automated Pipeline Error Report\n\n"
        f"- **Paper:** `{paper_dir}`\n"
        f"- **Failing Stage:** `{stage}`\n"
        f"- **Mode:** `{mode}` | **Model:** `{model}`\n"
        f"- **Initial Compile:** `{initial_outcome}`\n"
        f"- **Agent Outcome:** `{agent_outcome}`\n"
        f"- **Final Compile:** `{final_outcome}`\n"
        f"- **Commit:** `{commit_sha[:8]}`\n"
        f"- **Workflow Run:** {run_url}\n\n"
        f"### Extracted LaTeX Error Details\n```text\n{primary_error[:2000]}\n```\n\n"
        f"### Agent Report Excerpt\n{agent_excerpt}\n"
    )
    resp = requests.post(
        f"https://api.github.com/repos/{repo}/issues",
        headers=_gh_headers(token),
        json={"title": title, "body": body, "labels": [LABEL_NAME]},
        timeout=15,
    )
    resp.raise_for_status()
    created = resp.json()
    return {"action": "created_new", "issue_number": created["number"], "fingerprint": fingerprint}


def main():
    token = os.getenv("GITHUB_TOKEN", "")
    repo = os.getenv("GITHUB_REPOSITORY", "")
    if not token or not repo:
        print("Skipping issue_tracker: GITHUB_TOKEN or GITHUB_REPOSITORY not set.")
        return

    result = sync_pipeline_issue(
        repo=repo,
        token=token,
        paper_dir=os.getenv("PAPER_DIR", "papers/sample-paper"),
        mode=os.getenv("AGENT_MODE", "full_pipeline"),
        model=os.getenv("MODEL_NAME", "qwen2.5-coder:3b"),
        initial_outcome=os.getenv("INITIAL_OUTCOME", "unknown"),
        agent_outcome=os.getenv("AGENT_OUTCOME", "unknown"),
        final_outcome=os.getenv("FINAL_OUTCOME", "unknown"),
        run_url=os.getenv("RUN_URL", ""),
        commit_sha=os.getenv("GITHUB_SHA", "local"),
    )
    print(f"Issue tracker result: {result}")


if __name__ == "__main__":
    main()
