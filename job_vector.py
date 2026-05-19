from __future__ import annotations

import hashlib
import json
import math
import re
from pathlib import Path
from typing import Any

from job_config import PROJECT_ROOT, JobRagConfig, load_config
from job_skill_normalizer import extract_skills


DEFAULT_DOCS_PATH = PROJECT_ROOT / "data" / "job_rag" / "vector_docs.jsonl"
_MODEL_CACHE: dict[tuple[str, str], Any] = {}


class HashingEmbedder:
    def __init__(self, dim: int = 512):
        self.dim = dim

    def embed(self, text: str) -> list[float]:
        vec = [0.0] * self.dim
        tokens = self._tokens(text)
        for token in tokens:
            digest = hashlib.md5(token.encode("utf-8")).digest()
            index = int.from_bytes(digest[:4], "little") % self.dim
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            vec[index] += sign
        norm = math.sqrt(sum(value * value for value in vec)) or 1.0
        return [value / norm for value in vec]

    def embed_many(self, texts: list[str]) -> list[list[float]]:
        return [self.embed(text) for text in texts]

    def _tokens(self, text: str) -> list[str]:
        text = text.lower()
        english = re.findall(r"[a-z0-9_+\-./#]+", text)
        chinese = re.findall(r"[\u4e00-\u9fff]", text)
        skills = [skill.lower() for skill in extract_skills(text)]
        return english + chinese + skills


class SentenceTransformerEmbedder:
    def __init__(self, model_name: str, device: str = "cpu", local_files_only: bool = True):
        self.model_name = model_name
        self.device = device
        self.local_files_only = local_files_only
        key = (model_name, device)
        if key not in _MODEL_CACHE:
            try:
                from sentence_transformers import SentenceTransformer
            except Exception as exc:  # pragma: no cover - depends on runtime env
                raise RuntimeError(
                    "sentence-transformers is not installed. Run: "
                    "D:\\anaconda3\\envs\\RAGQnASystem\\python.exe -m pip install sentence-transformers>=3.0,<4.0"
                ) from exc
            _MODEL_CACHE[key] = SentenceTransformer(model_name, device=device, local_files_only=local_files_only)
        self.model = _MODEL_CACHE[key]

    def embed(self, text: str) -> list[float]:
        return self.embed_many([text])[0]

    def embed_many(self, texts: list[str]) -> list[list[float]]:
        vectors = self.model.encode(
            texts,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        return [vector.astype("float32").tolist() for vector in vectors]


def build_embedder(config: JobRagConfig) -> HashingEmbedder | SentenceTransformerEmbedder:
    provider = config.embedding.provider.strip().lower().replace("-", "_")
    if provider in {"hashing", "hash"}:
        return HashingEmbedder(config.milvus.embedding_dim)
    if provider in {"sentence_transformers", "sentence_transformer", "bge"}:
        return SentenceTransformerEmbedder(
            config.embedding.model,
            device=config.embedding.device,
            local_files_only=config.embedding.local_files_only,
        )
    raise RuntimeError(f"Unsupported embedding provider: {config.embedding.provider}")


def _validate_dim(vectors: list[list[float]], expected_dim: int) -> None:
    if not vectors:
        return
    actual_dim = len(vectors[0])
    if actual_dim != expected_dim:
        raise RuntimeError(
            f"Embedding dimension mismatch: model returns {actual_dim}, "
            f"but config.milvus.embedding_dim is {expected_dim}."
        )


def load_jsonl(path: str | Path | None = None) -> list[dict[str, Any]]:
    docs_path = Path(path) if path else DEFAULT_DOCS_PATH
    docs: list[dict[str, Any]] = []
    with docs_path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                docs.append(json.loads(line))
    return docs


class MilvusVectorStore:
    def __init__(self, config: JobRagConfig | None = None):
        self.config = config or load_config()
        self.embedder = build_embedder(self.config)

    def _collection(self, create: bool = False):
        try:
            from pymilvus import Collection, CollectionSchema, DataType, FieldSchema, connections, utility
        except Exception as exc:  # pragma: no cover - depends on runtime env
            raise RuntimeError("pymilvus is not installed, so Milvus vector search is unavailable.") from exc

        connections.connect(alias="default", host=self.config.milvus.host, port=self.config.milvus.port)
        name = self.config.milvus.collection
        if utility.has_collection(name):
            return Collection(name)
        if not create:
            raise RuntimeError(f"Milvus collection does not exist: {name}. Run build_milvus_index.py first.")

        fields = [
            FieldSchema(name="doc_id", dtype=DataType.VARCHAR, is_primary=True, max_length=128),
            FieldSchema(name="title", dtype=DataType.VARCHAR, max_length=512),
            FieldSchema(name="content", dtype=DataType.VARCHAR, max_length=8192),
            FieldSchema(name="source", dtype=DataType.VARCHAR, max_length=512),
            FieldSchema(name="doc_type", dtype=DataType.VARCHAR, max_length=128),
            FieldSchema(name="metadata", dtype=DataType.VARCHAR, max_length=4096),
            FieldSchema(name="vector", dtype=DataType.FLOAT_VECTOR, dim=self.config.milvus.embedding_dim),
        ]
        schema = CollectionSchema(fields, description="Job matching hybrid RAG documents")
        collection = Collection(name, schema=schema)
        index_params = {
            "index_type": "HNSW",
            "metric_type": "COSINE",
            "params": {"M": 8, "efConstruction": 64},
        }
        collection.create_index(field_name="vector", index_params=index_params)
        return collection

    def rebuild(self, docs_path: str | Path | None = None) -> dict[str, Any]:
        try:
            from pymilvus import connections, utility
        except Exception as exc:
            raise RuntimeError("pymilvus is not installed, so the Milvus index cannot be built.") from exc

        connections.connect(alias="default", host=self.config.milvus.host, port=self.config.milvus.port)
        name = self.config.milvus.collection
        if utility.has_collection(name):
            utility.drop_collection(name)
        collection = self._collection(create=True)
        docs = load_jsonl(docs_path)
        vectors = self.embedder.embed_many([doc["content"] for doc in docs])
        _validate_dim(vectors, self.config.milvus.embedding_dim)
        collection.insert(
            [
                [doc["id"] for doc in docs],
                [doc.get("title", "") for doc in docs],
                [doc.get("content", "")[:8000] for doc in docs],
                [doc.get("source", "") for doc in docs],
                [doc.get("doc_type", "") for doc in docs],
                [json.dumps({"skills": doc.get("skills", []), "entities": doc.get("entities", [])}, ensure_ascii=False) for doc in docs],
                vectors,
            ]
        )
        collection.flush()
        collection.load()
        return {
            "collection": name,
            "documents": len(docs),
            "embedding_provider": self.config.embedding.provider,
            "embedding_model": self.config.embedding.model,
            "embedding_dim": self.config.milvus.embedding_dim,
        }

    def search(self, query: str, top_k: int | None = None) -> list[dict[str, Any]]:
        top_k = top_k or self.config.retrieval.top_k
        collection = self._collection(create=False)
        collection.load()
        vector = self.embedder.embed(query)
        _validate_dim([vector], self.config.milvus.embedding_dim)
        results = collection.search(
            data=[vector],
            anns_field="vector",
            param={"metric_type": "COSINE", "params": {"ef": 64}},
            limit=top_k,
            output_fields=["doc_id", "title", "content", "source", "doc_type", "metadata"],
        )
        evidence: list[dict[str, Any]] = []
        for hit in results[0]:
            entity = hit.entity
            metadata_raw = entity.get("metadata") or "{}"
            try:
                metadata = json.loads(metadata_raw)
            except json.JSONDecodeError:
                metadata = {}
            metadata.update(
                {
                    "doc_id": entity.get("doc_id"),
                    "title": entity.get("title"),
                    "source": entity.get("source"),
                    "doc_type": entity.get("doc_type"),
                    "embedding_model": self.config.embedding.model,
                }
            )
            evidence.append(
                {
                    "source_type": "vector",
                    "text": f"{entity.get('title')}: {entity.get('content')}",
                    "score": float(hit.distance),
                    "metadata": metadata,
                }
            )
        return evidence


class LocalJsonVectorFallback:
    def __init__(self, config: JobRagConfig | None = None):
        self.config = config or load_config()
        self.warnings: list[str] = []
        try:
            self.embedder = build_embedder(self.config)
        except Exception as exc:
            self.embedder = HashingEmbedder(self.config.milvus.embedding_dim)
            self.warnings.append(f"Embedding model unavailable; local JSON fallback uses HashingEmbedder: {exc}")

    def search(self, query: str, top_k: int | None = None) -> list[dict[str, Any]]:
        top_k = top_k or self.config.retrieval.top_k
        query_vec = self.embedder.embed(query)
        scored: list[tuple[float, dict[str, Any]]] = []
        for doc in load_jsonl():
            doc_vec = self.embedder.embed(doc.get("content", ""))
            score = sum(a * b for a, b in zip(query_vec, doc_vec))
            scored.append((score, doc))
        scored.sort(key=lambda item: item[0], reverse=True)
        return [
            {
                "source_type": "vector_fallback",
                "text": f"{doc.get('title')}: {doc.get('content')}",
                "score": float(score),
                "metadata": {
                    "doc_id": doc.get("id"),
                    "title": doc.get("title"),
                    "source": doc.get("source"),
                    "doc_type": doc.get("doc_type"),
                    "skills": doc.get("skills", []),
                    "entities": doc.get("entities", []),
                    "embedding_model": self.config.embedding.model,
                },
            }
            for score, doc in scored[:top_k]
        ]


def vector_retrieve(query: str, config: JobRagConfig | None = None, top_k: int | None = None) -> tuple[list[dict[str, Any]], list[str]]:
    config = config or load_config()
    if not config.retrieval.use_vector:
        return [], []
    try:
        return MilvusVectorStore(config).search(query, top_k=top_k), []
    except Exception as exc:
        fallback = LocalJsonVectorFallback(config)
        warnings = [f"Milvus vector search unavailable; using local JSON fallback: {exc}"]
        warnings.extend(fallback.warnings)
        return fallback.search(query, top_k=top_k), warnings
