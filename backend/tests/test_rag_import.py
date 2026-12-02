def test_document_rag_imports_without_openai_key(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    from app.main.llm import document_rag

    assert document_rag.CHAT_MODEL_NAME == "gpt-3.5-turbo-0125"
    assert document_rag._chat_model is None
