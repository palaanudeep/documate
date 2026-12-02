from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from app.main.utils import extract_lcdocs_from_url, html_to_document

FIXTURE = Path(__file__).resolve().parents[2] / "evals" / "fixtures" / "cloudtech_company.html"


def test_html_fixture_extracts_company_content():
    html = FIXTURE.read_text()
    doc = html_to_document(html, "https://cloudtech.example/about")
    assert doc.metadata["source_type"] == "url"
    assert doc.metadata["url"] == "https://cloudtech.example/about"
    assert "CloudTech Solutions" in doc.metadata["title"]
    text = doc.page_content
    for term in ["CloudTech Solutions", "2020", "Robert Martinez", "85"]:
        assert term in text


def test_html_strips_nav_and_scripts():
    html = FIXTURE.read_text()
    doc = html_to_document(html, "https://cloudtech.example/about")
    assert "<script" not in doc.page_content.lower()
    assert "<nav" not in doc.page_content.lower()


def test_rejects_non_http_scheme():
    with pytest.raises(ValueError, match="Invalid URL scheme"):
        extract_lcdocs_from_url("ftp://example.com/file")


def test_rejects_hostless_url():
    with pytest.raises(ValueError, match="Invalid URL format"):
        extract_lcdocs_from_url("http://")


def test_extract_url_with_mocked_http():
    html = FIXTURE.read_text().encode("utf-8")
    fake = MagicMock()
    fake.status_code = 200
    fake.headers = {"content-type": "text/html; charset=utf-8"}
    fake.iter_content.return_value = [html]

    with patch("app.main.utils.requests.get", return_value=fake) as mocked:
        docs = extract_lcdocs_from_url("https://cloudtech.example/about")

    mocked.assert_called_once()
    assert len(docs) == 1
    assert docs[0].metadata["source_type"] == "url"
    assert "CloudTech Solutions" in docs[0].page_content
