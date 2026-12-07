from pathlib import Path

import chromadb

from agent_runtime.retrieval.policy_retriever import PolicyRetriever, split_policy_document

DOCS = Path(__file__).resolve().parent.parent / "docs" / "politicas"


def _bag_of_words_embedder(vocabulary: list[str]):
    """Embedder determinístico e offline: vetor de presença de termos."""

    async def embed(texts: list[str]) -> list[list[float]]:
        return [[1.0 if term in text.lower() else 0.0 for term in vocabulary] for text in texts]

    return embed


VOCAB = ["investigação", "eletrônicos", "bloqueio", "desbloqueio", "remessa", "dispositivo"]


def test_split_policy_document_returns_titled_sections() -> None:
    sections = split_policy_document(DOCS / "03-investigacao-de-contas.md")

    titles = [title for title, _ in sections]
    assert titles == ["3.1 Efeito do status", "3.2 Comunicação", "3.3 Encerramento"]
    assert all(body for _, body in sections)


async def test_retrieve_returns_most_relevant_policy_first() -> None:
    client = chromadb.EphemeralClient()
    retriever = await PolicyRetriever.build(DOCS, _bag_of_words_embedder(VOCAB), client)

    chunks = await retriever.retrieve("conta sob investigação", k=2)

    assert chunks[0].source == "03-investigacao-de-contas.md"
    assert len(chunks) == 2


async def test_build_is_idempotent_and_rebuilds_index() -> None:
    client = chromadb.EphemeralClient()
    embed = _bag_of_words_embedder(VOCAB)
    await PolicyRetriever.build(DOCS, embed, client)
    retriever = await PolicyRetriever.build(DOCS, embed, client)

    chunks = await retriever.retrieve("bloqueio", k=50)

    assert len({(c.source, c.section) for c in chunks}) == len(chunks)


async def test_open_policy_index_without_documents_returns_none(tmp_path, caplog) -> None:
    import logging

    from agent_runtime.retrieval.policy_retriever import open_policy_index

    caplog.set_level(logging.WARNING)
    empty_docs = tmp_path / "docs"
    empty_docs.mkdir()

    result = await open_policy_index(empty_docs, _bag_of_words_embedder(VOCAB), str(tmp_path / "chroma"))

    assert result is None
    assert "RAG de políticas desativado" in caplog.text


async def test_open_policy_index_reuses_index_when_documents_unchanged(tmp_path) -> None:
    from agent_runtime.retrieval.policy_retriever import open_policy_index

    calls: list[int] = []
    base = _bag_of_words_embedder(VOCAB)

    async def counting_embed(texts: list[str]) -> list[list[float]]:
        calls.append(len(texts))
        return await base(texts)

    chroma_path = str(tmp_path / "chroma")
    first = await open_policy_index(DOCS, counting_embed, chroma_path)
    embedded_on_first_run = sum(calls)
    second = await open_policy_index(DOCS, counting_embed, chroma_path)

    assert first is not None and second is not None
    assert embedded_on_first_run > 0
    assert sum(calls) == embedded_on_first_run  # reaproveitado: nenhum novo embedding


async def test_open_policy_index_rebuilds_when_documents_change(tmp_path) -> None:
    from agent_runtime.retrieval.policy_retriever import open_policy_index

    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "a.md").write_text("## Regra A\nTexto da regra A.\n", encoding="utf-8")
    chroma_path = str(tmp_path / "chroma")
    embed = _bag_of_words_embedder(VOCAB)
    await open_policy_index(docs, embed, chroma_path)

    (docs / "a.md").write_text("## Regra A\nTexto alterado sobre investigação.\n", encoding="utf-8")
    retriever = await open_policy_index(docs, embed, chroma_path)

    chunks = await retriever.retrieve("investigação", k=1)
    assert "investigação" in chunks[0].text


async def test_open_policy_index_embedding_failure_returns_none(tmp_path, caplog) -> None:
    import logging

    from agent_runtime.retrieval.policy_retriever import open_policy_index

    caplog.set_level(logging.WARNING)

    async def failing_embed(texts: list[str]) -> list[list[float]]:
        raise ConnectionError("ollama fora do ar")

    result = await open_policy_index(DOCS, failing_embed, str(tmp_path / "chroma"))

    assert result is None
    assert "falha na inicialização" in caplog.text
