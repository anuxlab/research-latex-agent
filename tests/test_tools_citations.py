import json
from unittest.mock import MagicMock, patch
import requests
from agent.tools import append_verified_bibtex, verify_bibtex_file


def test_verify_bibtex_file_doi_and_title(sample_workspace):
    def fake_get(url, **kwargs):
        resp = MagicMock()
        resp.status_code = 200
        if "10.1109/CVPR.2016.90" in url:
            resp.json.return_value = {
                "message": {"title": ["Deep Residual Learning for Image Recognition"]}
            }
        else:
            resp.json.return_value = {
                "message": {"items": [{"title": ["Attention Is All You Need"]}]}
            }
        return resp

    with patch("agent.tools.requests.get", side_effect=fake_get):
        out = verify_bibtex_file.invoke({"bib_path": "papers/demo/references.bib"})
        report = json.loads(out)
        by_key = {row["cite_key"]: row for row in report}
        assert by_key["he2016deep"]["status"] == "VERIFIED_BY_DOI"
        assert by_key["vaswani2017"]["status"] == "MATCHED_BY_TITLE"


def test_verify_bibtex_file_unverified_and_missing(sample_workspace):
    missing = verify_bibtex_file.invoke({"bib_path": "papers/demo/none.bib"})
    assert "BibTeX file not found" in missing

    resp_404 = MagicMock(status_code=404)
    with patch("agent.tools.requests.get", return_value=resp_404):
        out = verify_bibtex_file.invoke({"bib_path": "papers/demo/references.bib"})
        report = json.loads(out)
        assert all(row["status"] == "UNVERIFIED" for row in report)


def test_append_verified_bibtex_writes_and_deduplicates(sample_workspace):
    mock_resp = MagicMock()
    mock_resp.raise_for_status.return_value = None
    mock_resp.json.return_value = {
        "title": "Small Language Models for LaTeX Repair",
        "publication_year": 2025,
        "authorships": [
            {"author": {"display_name": "Ada Lovelace"}},
            {"author": {"display_name": "Alan Turing"}},
        ],
        "primary_location": {"source": {"display_name": "Journal of Automated Research"}},
        "doi": "https://doi.org/10.1234/slm.2025.01",
    }

    with patch("agent.tools.requests.get", return_value=mock_resp):
        first = append_verified_bibtex.invoke(
            {"bib_path": "papers/demo/references.bib", "openalex_id": "W99887766"}
        )
        assert "Appended verified BibTeX entry 'lovelace20257766'" in first

        # Calling again with the same OpenAlex ID should deduplicate cleanly
        second = append_verified_bibtex.invoke(
            {"bib_path": "papers/demo/references.bib", "openalex_id": "W99887766"}
        )
        assert "already exists" in second

    bib_text = (sample_workspace / "papers" / "demo" / "references.bib").read_text(encoding="utf-8")
    assert "@article{lovelace20257766," in bib_text
    assert "author = {Ada Lovelace and Alan Turing}" in bib_text
    assert "doi = {10.1234/slm.2025.01}" in bib_text


def test_append_verified_bibtex_handles_api_error(sample_workspace):
    with patch("agent.tools.requests.get", side_effect=requests.HTTPError("500 error")):
        out = append_verified_bibtex.invoke(
            {"bib_path": "papers/demo/references.bib", "openalex_id": "W00000000"}
        )
        assert "Failed to append BibTeX" in out
