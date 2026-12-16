import json
from unittest.mock import MagicMock, patch
import requests
from agent.tools import fetch_webpage_text, search_openalex_papers, searxng_web_search


def test_searxng_and_fetch_webpage(monkeypatch):
    monkeypatch.setenv("SEARXNG_URL", "http://localhost:8080/search")
    mock_resp = MagicMock()
    mock_resp.json.return_value = {
        "results": [{"title": "LaTeX CI", "url": "https://example.org", "content": "Guide text"}]
    }
    mock_resp.raise_for_status.return_value = None

    with patch("agent.tools.requests.get", return_value=mock_resp):
        out = searxng_web_search.invoke({"query": "latex ci"})
        assert json.loads(out)[0]["title"] == "LaTeX CI"

    html_resp = MagicMock()
    html_resp.text = "<html><head><script>bad()</script></head><body><h1>Paper</h1><p>Hello world.</p></body></html>"
    html_resp.raise_for_status.return_value = None
    with patch("agent.tools.requests.get", return_value=html_resp):
        text = fetch_webpage_text.invoke({"url": "https://example.org/page"})
        assert "Paper Hello world." in text
        assert "bad()" not in text


def test_search_openalex_error_handling():
    with patch("agent.tools.requests.get", side_effect=requests.ConnectionError("offline")):
        out = search_openalex_papers.invoke({"query": "attention"})
        assert "OpenAlex search failed" in out
