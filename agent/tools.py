import json
import os
import re
from pathlib import Path
from typing import Optional

import requests
from langchain_core.tools import tool
from pybtex.database import parse_file

HTTP_HEADERS = {"User-Agent": "ResearchLatexAgent/2.0 (mailto:ci@example.org)"}


def _safe_path(relative_path: str) -> Path:
    workspace_root = Path.cwd().resolve()
    target = (workspace_root / relative_path).resolve()
    try:
        target.relative_to(workspace_root)
    except ValueError as exc:
        raise ValueError(f"Path escapes workspace: {relative_path}") from exc
    return target


def extract_latex_errors_from_text(log_text: str, max_blocks: int = 8) -> str:
    """Extract fatal LaTeX errors, runaway arguments, and file:line errors from a .log string."""
    lines = log_text.splitlines()
    errors = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if (
            line.startswith("!")
            or line.startswith("Runaway argument?")
            or re.search(r"\.tex:\d+:\s", line)
        ):
            snippet = "\n".join(lines[i : min(i + 8, len(lines))])
            errors.append(snippet)
            i += 6
        else:
            i += 1

    if not errors:
        return "No fatal LaTeX errors found in log."
    return "\n---\n".join(errors[:max_blocks])


@tool
def parse_latex_log(log_path: str) -> str:
    """Parse a LaTeX .log file and return error blocks with line numbers and runaway arguments."""
    path = _safe_path(log_path)
    if not path.exists():
        return f"Log file not found at {log_path}."
    log_text = path.read_text(encoding="utf-8", errors="ignore")
    return extract_latex_errors_from_text(log_text)


@tool
def read_latex_window(file_path: str, start_line: int = 1, end_line: int = 140) -> str:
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
def create_paper_scaffold(
    tex_path: str,
    title: str,
    authors: str = "Research Author",
    abstract: str = "Abstract pending completion.",
    template_format: str = "article",
    bib_stem: str = "references",
) -> str:
    """Create a clean, compilable LaTeX paper scaffold with standard research sections."""
    path = _safe_path(tex_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    fmt_map = {
        "IEEEtran": "\\documentclass[conference]{IEEEtran}",
        "acmart": "\\documentclass[sigconf]{acmart}",
        "springer_lncs": "\\documentclass[runningheads]{llncs}",
        "arxiv_preprint": "\\documentclass[11pt]{article}\n\\usepackage[margin=1in]{geometry}",
        "article": "\\documentclass[11pt]{article}",
        "none": "\\documentclass[11pt]{article}",
    }
    doc_class = fmt_map.get(template_format, "\\documentclass[11pt]{article}")

    content = (
        f"{doc_class}\n"
        "\\usepackage{amsmath,amssymb}\n"
        "\\usepackage{graphicx}\n"
        "\\usepackage{booktabs}\n"
        "\\usepackage{cite}\n"
        "\\usepackage{hyperref}\n\n"
        f"\\title{{{title}}}\n"
        f"\\author{{{authors}}}\n"
        "\\date{\\today}\n\n"
        "\\begin{document}\n"
        "\\maketitle\n\n"
        "\\begin{abstract}\n"
        f"{abstract}\n"
        "\\end{abstract}\n\n"
        "\\section{Introduction}\n"
        "% Draft introduction here.\n\n"
        "\\section{Related Work}\n"
        "% Draft related work with verified citations here.\n\n"
        "\\section{Methodology}\n"
        "% Draft methodology here.\n\n"
        "\\section{Experiments and Discussion}\n"
        "% Draft experimental setup, results, and discussion here.\n\n"
        "\\section{Conclusion}\n"
        "% Draft conclusion here.\n\n"
        "\\bibliographystyle{plain}\n"
        f"\\bibliography{{{bib_stem}}}\n"
        "\\end{document}\n"
    )
    path.write_text(content, encoding="utf-8")

    bib_path = path.parent / f"{bib_stem}.bib"
    if not bib_path.exists():
        bib_path.write_text("", encoding="utf-8")

    return f"Created compilable LaTeX scaffold at {tex_path} (format={template_format})."


@tool
def upsert_latex_section(file_path: str, section_title: str, section_body: str) -> str:
    """Replace an existing \section{section_title} body or insert a new section before bibliography/end."""
    path = _safe_path(file_path)
    if not path.exists():
        return f"File not found: {file_path}"

    content = path.read_text(encoding="utf-8")
    escaped_title = re.escape(section_title)
    pattern = re.compile(
        rf"(\\section\{{{escaped_title}\}}\s*\n)(.*?)(?=\\section\{{|\\bibliographystyle\{{|\\bibliography\{{|\\end\{{document\}})",
        re.DOTALL,
    )

    clean_body = section_body.strip() + "\n\n"
    if pattern.search(content):
        updated = pattern.sub(lambda m: m.group(1) + clean_body, content, count=1)
        path.write_text(updated, encoding="utf-8")
        return f"Updated section '{section_title}' in {file_path}."

    # Insert before bibliography or \end{document}
    anchor = re.search(r"(\\bibliographystyle\{|\\bibliography\{|\\end\{document\})", content)
    new_block = f"\\section{{{section_title}}}\n{clean_body}"
    if anchor:
        idx = anchor.start()
        updated = content[:idx] + new_block + content[idx:]
    else:
        updated = content + "\n" + new_block

    path.write_text(updated, encoding="utf-8")
    return f"Inserted new section '{section_title}' into {file_path}."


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
                "snippet": (r.get("content") or "")[:280],
            }
            for r in results
        ]
        return json.dumps(compact, indent=2)
    except Exception as exc:
        return f"SearXNG query failed: {exc}"


@tool
def fetch_webpage_text(url: str, max_chars: int = 2500) -> str:
    """Fetch a webpage URL and return cleaned plain text for claim validation or content drafting."""
    if not url.startswith(("http://", "https://")):
        return "Invalid URL: must start with http:// or https://."
    try:
        resp = requests.get(url, headers=HTTP_HEADERS, timeout=12)
        resp.raise_for_status()
        html = resp.text
        text = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", html, flags=re.DOTALL | re.IGNORECASE)
        text = re.sub(r"<[^>]+>", " ", text)
        text = re.sub(r"\s+", " ", text).strip()
        return text[:max_chars]
    except Exception as exc:
        return f"Failed to fetch {url}: {exc}"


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

    raw = path.read_text(encoding="utf-8").strip()
    if not raw:
        return json.dumps([], indent=2)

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
        return f"Appended verified BibTeX entry '{cite_key}' to {bib_path}. Use \\cite{{{cite_key}}} in LaTeX."
    except Exception as exc:
        return f"Failed to append BibTeX for {openalex_id}: {exc}"
