import json
import os
import re
from pathlib import Path
from typing import Optional

import requests
from langchain_core.tools import tool
from pybtex.database import parse_file

HTTP_HEADERS = {"User-Agent": "ResearchLatexAgent/1.0 (mailto:ci@example.org)"}


def _safe_path(relative_path: str) -> Path:
    workspace_root = Path.cwd().resolve()
    target = (workspace_root / relative_path).resolve()
    try:
        target.relative_to(workspace_root)
    except ValueError as exc:
        raise ValueError(f"Path escapes workspace: {relative_path}") from exc
    return target


@tool
def parse_latex_log(log_path: str) -> str:
    """Parse a LaTeX .log file and return error blocks with line numbers."""
    path = _safe_path(log_path)
    if not path.exists():
        return f"Log file not found at {log_path}."

    lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
    errors = []
    for idx, line in enumerate(lines):
        if line.startswith("!") or re.search(r":\d+:\s", line):
            snippet = "\n".join(lines[idx : min(idx + 8, len(lines))])
            errors.append(snippet)

    if not errors:
        return "No fatal LaTeX errors found in log."
    return "\n---\n".join(errors[:6])


@tool
def read_latex_window(file_path: str, start_line: int = 1, end_line: int = 120) -> str:
    """Read a numbered line window from a .tex or .bib file."""
    path = _safe_path(file_path)
    if not path.exists():
        return f"File not found: {file_path}"

    lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
    if not lines:
        return f"File {file_path} is empty."

    start = max(1, start_line)
    end = min(len(lines), end_line)
    if start > end:
        return f"Requested range {start_line}-{end_line} is outside file length ({len(lines)} lines)."

    numbered = [f"{i}: {lines[i - 1]}" for i in range(start, end + 1)]
    return f"Showing lines {start}-{end} of {len(lines)}:\n" + "\n".join(numbered)


@tool
def apply_latex_patch(file_path: str, old_snippet: str, new_snippet: str) -> str:
    """Replace an exact snippet in a .tex or .bib file. Fails if old_snippet is not unique."""
    path = _safe_path(file_path)
    if not path.exists():
        return f"File not found: {file_path}"

    content = path.read_text(encoding="utf-8")
    count = content.count(old_snippet)
    if count == 0:
        return "Patch failed: old_snippet not found verbatim. Re-read the exact lines first."
    if count > 1:
        return f"Patch failed: old_snippet matched {count} times. Include more surrounding context."

    updated = content.replace(old_snippet, new_snippet, 1)
    path.write_text(updated, encoding="utf-8")
    return f"Successfully patched {file_path}."


@tool
def searxng_web_search(query: str, max_results: int = 5) -> str:
    """Search the open web via the local ephemeral SearXNG JSON API."""
    url = os.getenv("SEARXNG_URL", "")
    if not url:
        return "SearXNG is disabled for this run."

    try:
        resp = requests.get(
            url,
            params={"q": query, "format": "json"},
            headers=HTTP_HEADERS,
            timeout=15,
        )
        resp.raise_for_status()
        results = resp.json().get("results", [])[:max_results]
        compact = [
            {
                "title": r.get("title", ""),
                "url": r.get("url", ""),
                "snippet": (r.get("content") or "")[:240],
            }
            for r in results
        ]
        return json.dumps(compact, indent=2)
    except Exception as exc:
        return f"SearXNG query failed: {exc}"


@tool
def search_openalex_papers(query: str, max_results: int = 5) -> str:
    """Search OpenAlex for scholarly papers. Returns verified titles, authors, years, DOIs, and OpenAlex IDs."""
    try:
        resp = requests.get(
            "https://api.openalex.org/works",
            params={"search": query, "per-page": max_results},
            headers=HTTP_HEADERS,
            timeout=15,
        )
        resp.raise_for_status()
        works = resp.json().get("results", [])
        out = []
        for w in works:
            authors = [
                a["author"]["display_name"]
                for a in w.get("authorships", [])[:4]
                if a.get("author")
            ]
            out.append(
                {
                    "openalex_id": w.get("id", "").split("/")[-1],
                    "title": w.get("title"),
                    "year": w.get("publication_year"),
                    "authors": authors,
                    "doi": w.get("doi"),
                    "cited_by_count": w.get("cited_by_count"),
                }
            )
        return json.dumps(out, indent=2)
    except Exception as exc:
        return f"OpenAlex search failed: {exc}"


@tool
def verify_bibtex_file(bib_path: str) -> str:
    """Validate every citation in a .bib file against Crossref by DOI or title."""
    path = _safe_path(bib_path)
    if not path.exists():
        return f"BibTeX file not found: {bib_path}"

    bib_data = parse_file(str(path))
    report = []
    for key, entry in bib_data.entries.items():
        title = entry.fields.get("title", "").replace("{", "").replace("}", "")
        doi = entry.fields.get("doi", "").strip()
        status = "UNVERIFIED"
        matched_title: Optional[str] = None

        try:
            if doi:
                r = requests.get(
                    f"https://api.crossref.org/works/{doi}",
                    headers=HTTP_HEADERS,
                    timeout=10,
                )
                if r.status_code == 200:
                    matched_title = r.json()["message"].get("title", [""])[0]
                    status = "VERIFIED_BY_DOI"
            elif title:
                r = requests.get(
                    "https://api.crossref.org/works",
                    params={"query.title": title, "rows": 1},
                    headers=HTTP_HEADERS,
                    timeout=10,
                )
                if r.status_code == 200:
                    items = r.json()["message"].get("items", [])
                    if items:
                        matched_title = items[0].get("title", [""])[0]
                        status = "MATCHED_BY_TITLE"
        except Exception as exc:
            status = f"ERROR: {exc}"

        report.append(
            {
                "cite_key": key,
                "bib_title": title,
                "status": status,
                "crossref_match": matched_title,
            }
        )
    return json.dumps(report, indent=2)


@tool
def append_verified_bibtex(bib_path: str, openalex_id: str) -> str:
    """Fetch verified metadata from OpenAlex by ID (e.g. W2741809807) and append a clean BibTeX entry."""
    path = _safe_path(bib_path)
    try:
        resp = requests.get(
            f"https://api.openalex.org/works/{openalex_id}",
            headers=HTTP_HEADERS,
            timeout=15,
        )
        resp.raise_for_status()
        w = resp.json()

        title = (w.get("title") or "Untitled").replace("{", "").replace("}", "")
        year = w.get("publication_year") or "n.d."
        authors = [
            a["author"]["display_name"]
            for a in w.get("authorships", [])
            if a.get("author")
        ]
        author_str = " and ".join(authors) if authors else "Unknown"
        first_last = authors[0].split()[-1].lower() if authors else "ref"
        cite_key = re.sub(r"[^a-z0-9]", "", f"{first_last}{year}{openalex_id[-4:].lower()}")

        existing = path.read_text(encoding="utf-8") if path.exists() else ""
        if f"{{{cite_key}," in existing:
            return f"BibTeX entry '{cite_key}' already exists in {bib_path}."

        venue = (
            (w.get("primary_location") or {})
            .get("source", {}) or {}
        ).get("display_name", "")
        doi = (w.get("doi") or "").replace("https://doi.org/", "")

        entry = (
            f"\n@article{{{cite_key},\n"
            f"  title = {{{title}}},\n"
            f"  author = {{{author_str}}},\n"
            f"  year = {{{year}}},\n"
            + (f"  journal = {{{venue}}},\n" if venue else "")
            + (f"  doi = {{{doi}}},\n" if doi else "")
            + "}\n"
        )
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(entry)
        return f"Appended verified BibTeX entry '{cite_key}' to {bib_path}."
    except Exception as exc:
        return f"Failed to append BibTeX for {openalex_id}: {exc}"
