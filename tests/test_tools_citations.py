import json
from unittest.mock import MagicMock, patch
from agent.tools import append_verified_bibtex, verify_bibtex_file


def test_verify_and_append_bibtex(sample_workspace):
    mock_resp = MagicMock()
    mock_resp.raise_for_status.return_value = None
    mock_resp.json.return_value = {
        "title": "Small Language Models for LaTeX Repair",
        "publication_year": 2025,
        "authorships": [{"author": {"display_name": "Ada Lovelace"}}],
        "primary_location": {"source": {"display_name": "Journal of CI"}},
        "doi": "https://doi.org/10.1234/slm.2025",
    }

    with patch("agent.tools.requests.get", return_value=mock_resp):
        first = append_verified_bibtex.invoke(
            {"bib_path": "papers/demo/references.bib", "openalex_id": "W99887766"}
        )
        assert "lovelace20257766" in first
        assert "\\cite{lovelace20257766}" in first

        dup = append_verified_bibtex.invoke(
            {"bib_path": "papers/demo/references.bib", "openalex_id": "W99887766"}
        )
        assert "already exists" in dup

    resp_404 = MagicMock(status_code=404)
    with patch("agent.tools.requests.get", return_value=resp_404):
        rep = json.loads(verify_bibtex_file.invoke({"bib_path": "papers/demo/references.bib"}))
        assert len(rep) == 3
