import asyncio
import hashlib
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import chromadb
import litellm

from agent_runtime.config import RuntimeSettings

Embedder = Callable[[list[str]], Awaitable[list[list[float]]]]
COLLECTION_NAME = "politicas"
HASH_METADATA_KEY = "docs_hash"
logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class PolicyChunk:
    source: str
    section: str
    text: str
    distance: float


def split_policy_document(path: Path) -> list[tuple[str, str]]:
    """Divide um documento Markdown em seções (`## `). Retorna pares (título, texto)."""
    sections: list[tuple[str, str]] = []
    title: str | None = None
    buffer: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            if title is not None and buffer:
                sections.append((title, "\n".join(buffer).strip()))
            title, buffer = line[3:].strip(), []
        elif title is not None:
            buffer.append(line)
    if title is not None and buffer:
        sections.append((title, "\n".join(buffer).strip()))
    return [(t, body) for t, body in sections if body]


def hash_policy_documents(docs_dir: Path) -> str:
    """Impressão digital dos documentos: muda quando qualquer Markdown muda."""
    digest = hashlib.sha256()
    for path in sorted(docs_dir.glob("*.md")):
        digest.update(path.name.encode("utf-8"))
        digest.update(path.read_bytes())
    return digest.hexdigest()


def make_litellm_embedder(settings: RuntimeSettings) -> Embedder:
    """Embeddings locais via LiteLLM/Ollama."""

    async def embed(texts: list[str]) -> list[list[float]]:
        response = await litellm.aembedding(
            model=settings.embedding_model,
            input=texts,
            api_base=settings.ollama_api_base,
        )
        return [item["embedding"] for item in response.data]

    return embed


class PolicyRetriever:
    """Recupera trechos de políticas (RAG) a partir de um índice ChromaDB."""

    def __init__(self, collection: Any, embed: Embedder) -> None:
        self._collection = collection
        self._embed = embed

    @classmethod
    async def build(
        cls, docs_dir: Path, embed: Embedder, client: chromadb.ClientAPI
    ) -> "PolicyRetriever":
        """Reconstrói o índice a partir dos documentos Markdown do diretório."""
        try:
            client.delete_collection(COLLECTION_NAME)
        except Exception:  # coleção inexistente na primeira execução
            pass
        collection = client.create_collection(
            COLLECTION_NAME,
            metadata={"hnsw:space": "cosine", HASH_METADATA_KEY: hash_policy_documents(docs_dir)},
        )

        ids: list[str] = []
        texts: list[str] = []
        metadatas: list[dict[str, str]] = []
        for path in sorted(docs_dir.glob("*.md")):
            for index, (section, body) in enumerate(split_policy_document(path)):
                ids.append(f"{path.stem}-{index}")
                texts.append(f"{section}\n{body}")
                metadatas.append({"source": path.name, "section": section})

        if texts:
            embeddings = await embed(texts)
            collection.add(ids=ids, documents=texts, embeddings=embeddings, metadatas=metadatas)
        return cls(collection, embed)

    async def retrieve(self, query: str, k: int = 3) -> list[PolicyChunk]:
        [query_embedding] = await self._embed([query])
        result = await asyncio.to_thread(
            self._collection.query, query_embeddings=[query_embedding], n_results=k
        )
        chunks: list[PolicyChunk] = []
        for text, meta, distance in zip(
            result["documents"][0], result["metadatas"][0], result["distances"][0], strict=True
        ):
            chunks.append(
                PolicyChunk(
                    source=meta["source"],
                    section=meta["section"],
                    text=text,
                    distance=float(distance),
                )
            )
        return chunks


async def open_policy_index(
    docs_dir: Path,
    embed: Embedder,
    chroma_path: str,
) -> PolicyRetriever | None:
    """Abre o índice persistente, reconstruindo-o só se os documentos mudaram.

    Não interrompe a aplicação: sem documentos ou com falha de embedding, registra um aviso
    e retorna None. Sem retriever, a revisão segue sem trechos de política.
    """
    try:
        if not any(docs_dir.glob("*.md")):
            logger.warning("RAG de políticas desativado: nenhum documento .md em %s", docs_dir)
            return None

        client = chromadb.PersistentClient(path=chroma_path)
        current_hash = hash_policy_documents(docs_dir)
        try:
            existing = client.get_collection(COLLECTION_NAME)
        except Exception:
            existing = None

        if existing is not None and existing.metadata and existing.metadata.get(HASH_METADATA_KEY) == current_hash \
                and existing.count() > 0:
            logger.info("Índice de políticas reaproveitado (%s chunks)", existing.count())
            return PolicyRetriever(existing, embed)

        retriever = await PolicyRetriever.build(docs_dir, embed, client)
        count = retriever._collection.count()
        if count == 0:
            logger.warning("RAG de políticas desativado: os documentos em %s não geraram trechos", docs_dir)
            return None
        logger.info("Índice de políticas reconstruído (%s chunks)", count)
        return retriever
    except Exception as exc:  # embedding indisponível, disco, etc.: segue sem RAG
        logger.warning("RAG de políticas desativado por falha na inicialização: %s", type(exc).__name__)
        return None
