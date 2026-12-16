import json
from unittest.mock import MagicMock, patch
import requests
from agent.tools import search_openalex_papers, searxng_web_search


def test_searxng_disabled_returns_notice(monkeypatch):
    monkeypatch.delenv("SEARXNG_URL", raising=False)
    out = searxng_web_search.invoke({"query": "latex automation"})
    assert "SearXNG is disabled" in out


def test_searxng_success_returns_compact_json(monkeypatch):
    monkeypatch.setenv("SEARXNG_URL", "http://localhost:8080/search")
    mock_resp = MagicMock()
    mock_resp.json.return_value = {
        "results": [
            {
                "title": "LaTeX CI Guide",
                "url": "https://example.org/latex-ci",
                "content": "A" * 300,
            }
        ]
    }
    mock_resp.raise_for_status.return_value = None

    with patch("agent.tools.requests.get", return_value=mock_resp) as mock_get:
        out = searxng_web_search.invoke({"query": "latex ci", "max_results": 3})
        mock_get.assert_called_once()
        data = json.loads(out)
        assert len(data) == 1
        assert data[0]["title"] == "LaTeX CI Guide"
        assert len(data[0]["snippet"]) == 240


def test_searxng_handles_network_error(monkeypatch):
    monkeypatch.setenv("SEARXNG_URL", "http://localhost:8080/search")
    with patch("agent.tools.requests.get", side_effect=requests.Timeout("timed out")):
        out = searxng_web_search.invoke({"query": "latex ci"})
        assert "SearXNG query failed" in out


def test_search_openalex_papers_success():
    mock_resp = MagicMock()
    mock_resp.json.return_value = {
        "results": [
            {
                "id": "https://openalex.org/W2741809807",
                "title": "Attention Is All You Need",
                "publication_year": 2017,
                "authorships": [
                    {"author": {"display_name": "Ashish Vaswani"}},
                    {"author": {"display_name": "Noam Shazeer"}},
                ],
                "doi": "https://doi.org/10.48550/arXiv.1706.03762",
                "cited_by_count": 120000,
            }
        ]
    }
    mock_resp.raise_for_status.return_value = None

    with patch("agent.tools.requests.get", return_value=mock_resp):
        out = search_openalex_papers.invoke({"query": "attention", "max_results": 2})
        data = json.loads(out)
        assert len(data) == 1
        assert data[0]["openalex_id"] == "W2741809807"
        assert data[0]["year"] == 2017
        assert data[0]["authors"] == ["Ashish Vaswani", "Noam Shazeer"]


def test_search_openalex_handles_error():
    with patch("agent.tools.requests.get", side_effect=requests.ConnectionError("offline")):
        out = search_openalex_papers.invoke({"query": "attention"})
        assert "OpenAlex search failed" in out
