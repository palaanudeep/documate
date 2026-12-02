from app.main.citations import format_citations


class FakeDoc:
    def __init__(self, page_content, metadata):
        self.page_content = page_content
        self.metadata = metadata


def test_pdf_citation_uses_page_not_url():
    docs = [
        FakeDoc(
            "TechVentures was founded in 2018 on page one of the report.",
            {
                "source_type": "pdf",
                "page": 0,
                "chunk_id": 3,
                "source": "test.pdf",
            },
        )
    ]
    citations = format_citations(docs)
    assert len(citations) == 1
    citation = citations[0]
    assert citation["source_type"] == "pdf"
    assert citation["page"] == 0
    assert citation["url"] is None
    assert citation["title"] is None
    assert citation["chunk_id"] == 3
    assert citation["source"] == "test.pdf"
    assert "TechVentures" in citation["text"]


def test_url_citation_uses_link_not_page():
    docs = [
        FakeDoc(
            "CloudTech Solutions started in 2020 in Seattle.",
            {
                "source_type": "url",
                "url": "https://example.com/about",
                "title": "About Us",
                "chunk_id": 5,
                "source": "https://example.com/about",
            },
        )
    ]
    citations = format_citations(docs)
    assert len(citations) == 1
    citation = citations[0]
    assert citation["source_type"] == "url"
    assert citation["url"] == "https://example.com/about"
    assert citation["title"] == "About Us"
    assert citation["page"] is None
    assert citation["chunk_id"] == 5


def test_pdf_default_when_source_type_missing():
    docs = [
        FakeDoc("Plain extracted page.", {"page": 2, "chunk_id": 1, "source": "doc.pdf"})
    ]
    citations = format_citations(docs)
    assert citations[0]["source_type"] == "pdf"
    assert citations[0]["page"] == 2


def test_long_snippet_is_truncated():
    docs = [FakeDoc("x" * 250, {"source_type": "pdf", "page": 1, "chunk_id": 0, "source": "a.pdf"})]
    citations = format_citations(docs)
    assert citations[0]["text"].endswith("...")
    assert len(citations[0]["text"]) == 203


def test_duplicate_chunks_are_deduped():
    docs = [
        FakeDoc("one", {"source_type": "pdf", "page": 0, "chunk_id": 1, "source": "a.pdf"}),
        FakeDoc("one again", {"source_type": "pdf", "page": 0, "chunk_id": 1, "source": "a.pdf"}),
    ]
    citations = format_citations(docs)
    assert len(citations) == 1
