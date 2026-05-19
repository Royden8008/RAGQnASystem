from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parent
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config" / "job_rag.yaml"
DEFAULT_LOCAL_CONFIG_PATH = PROJECT_ROOT / "config" / "job_rag.local.yaml"


@dataclass
class Neo4jConfig:
    uri: str = "http://localhost:7474"
    user: str = "neo4j"
    password: str = "your_neo4j_password"
    database: str = "neo4j"


@dataclass
class OllamaConfig:
    enabled: bool = True
    host: str = "http://127.0.0.1:11434"
    model: str = "deepseek-r1:7b"
    temperature: float = 0.2


@dataclass
class MilvusConfig:
    host: str = "127.0.0.1"
    port: str = "19530"
    collection: str = "job_rag_docs"
    embedding_dim: int = 512


@dataclass
class EmbeddingConfig:
    provider: str = "sentence_transformers"
    model: str = "BAAI/bge-small-zh-v1.5"
    device: str = "cpu"
    local_files_only: bool = True


@dataclass
class RetrievalConfig:
    use_graph: bool = True
    use_vector: bool = True
    top_k: int = 5


@dataclass
class AppConfig:
    enable_evidence: bool = True
    debug: bool = False


@dataclass
class JobRagConfig:
    neo4j: Neo4jConfig
    ollama: OllamaConfig
    milvus: MilvusConfig
    embedding: EmbeddingConfig
    retrieval: RetrievalConfig
    app: AppConfig


def _load_yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        import yaml  # type: ignore
    except Exception:
        return _load_simple_yaml(path)
    with path.open("r", encoding="utf-8") as f:
        loaded = yaml.safe_load(f) or {}
    if not isinstance(loaded, dict):
        return {}
    return loaded


def _load_simple_yaml(path: Path) -> dict[str, Any]:
    data: dict[str, Any] = {}
    current_section: dict[str, Any] | None = None
    with path.open("r", encoding="utf-8") as f:
        for raw_line in f:
            line = raw_line.split("#", 1)[0].rstrip()
            if not line.strip():
                continue
            if not line.startswith(" ") and line.endswith(":"):
                section_name = line[:-1].strip()
                current_section = {}
                data[section_name] = current_section
                continue
            if current_section is None or ":" not in line:
                continue
            key, value = line.strip().split(":", 1)
            current_section[key.strip()] = _parse_scalar(value.strip())
    return data


def _parse_scalar(value: str) -> Any:
    if value.lower() in {"true", "false"}:
        return value.lower() == "true"
    if (value.startswith('"') and value.endswith('"')) or (value.startswith("'") and value.endswith("'")):
        return value[1:-1]
    try:
        return int(value)
    except ValueError:
        pass
    try:
        return float(value)
    except ValueError:
        return value


def _section(data: dict[str, Any], name: str) -> dict[str, Any]:
    value = data.get(name, {})
    return value if isinstance(value, dict) else {}


def _env(name: str, default: Any) -> Any:
    value = os.getenv(name)
    return default if value in (None, "") else value


def _env_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value in (None, ""):
        return default
    return value.strip().lower() in {"1", "true", "yes", "y", "on"}


def _env_int(name: str, default: int) -> int:
    value = os.getenv(name)
    if value in (None, ""):
        return default
    try:
        return int(value)
    except ValueError:
        return default


def _env_float(name: str, default: float) -> float:
    value = os.getenv(name)
    if value in (None, ""):
        return default
    try:
        return float(value)
    except ValueError:
        return default


def load_config(path: str | Path | None = None) -> JobRagConfig:
    config_path = Path(path) if path else DEFAULT_CONFIG_PATH
    raw = _load_yaml(config_path)
    if path is None and DEFAULT_LOCAL_CONFIG_PATH.exists():
        raw = _deep_merge(raw, _load_yaml(DEFAULT_LOCAL_CONFIG_PATH))

    neo4j_raw = _section(raw, "neo4j")
    ollama_raw = _section(raw, "ollama")
    milvus_raw = _section(raw, "milvus")
    embedding_raw = _section(raw, "embedding")
    retrieval_raw = _section(raw, "retrieval")
    app_raw = _section(raw, "app")

    neo4j = Neo4jConfig(
        uri=str(_env("RAGQNA_NEO4J_URI", neo4j_raw.get("uri", Neo4jConfig.uri))),
        user=str(_env("RAGQNA_NEO4J_USER", neo4j_raw.get("user", Neo4jConfig.user))),
        password=str(_env("RAGQNA_NEO4J_PASSWORD", neo4j_raw.get("password", Neo4jConfig.password))),
        database=str(_env("RAGQNA_NEO4J_DATABASE", neo4j_raw.get("database", Neo4jConfig.database))),
    )
    ollama = OllamaConfig(
        enabled=_env_bool("RAGQNA_OLLAMA_ENABLED", bool(ollama_raw.get("enabled", OllamaConfig.enabled))),
        host=str(_env("OLLAMA_HOST", ollama_raw.get("host", OllamaConfig.host))),
        model=str(_env("RAGQNA_OLLAMA_MODEL", ollama_raw.get("model", OllamaConfig.model))),
        temperature=_env_float("RAGQNA_OLLAMA_TEMPERATURE", float(ollama_raw.get("temperature", OllamaConfig.temperature))),
    )
    milvus = MilvusConfig(
        host=str(_env("RAGQNA_MILVUS_HOST", milvus_raw.get("host", MilvusConfig.host))),
        port=str(_env("RAGQNA_MILVUS_PORT", milvus_raw.get("port", MilvusConfig.port))),
        collection=str(_env("RAGQNA_MILVUS_COLLECTION", milvus_raw.get("collection", MilvusConfig.collection))),
        embedding_dim=_env_int("RAGQNA_EMBEDDING_DIM", int(milvus_raw.get("embedding_dim", MilvusConfig.embedding_dim))),
    )
    embedding = EmbeddingConfig(
        provider=str(_env("RAGQNA_EMBEDDING_PROVIDER", embedding_raw.get("provider", EmbeddingConfig.provider))),
        model=str(_env("RAGQNA_EMBEDDING_MODEL", embedding_raw.get("model", EmbeddingConfig.model))),
        device=str(_env("RAGQNA_EMBEDDING_DEVICE", embedding_raw.get("device", EmbeddingConfig.device))),
        local_files_only=_env_bool("RAGQNA_EMBEDDING_LOCAL_FILES_ONLY", bool(embedding_raw.get("local_files_only", EmbeddingConfig.local_files_only))),
    )
    retrieval = RetrievalConfig(
        use_graph=_env_bool("RAGQNA_USE_GRAPH", bool(retrieval_raw.get("use_graph", RetrievalConfig.use_graph))),
        use_vector=_env_bool("RAGQNA_USE_VECTOR", bool(retrieval_raw.get("use_vector", RetrievalConfig.use_vector))),
        top_k=_env_int("RAGQNA_TOP_K", int(retrieval_raw.get("top_k", RetrievalConfig.top_k))),
    )
    app = AppConfig(
        enable_evidence=_env_bool("RAGQNA_ENABLE_EVIDENCE", bool(app_raw.get("enable_evidence", AppConfig.enable_evidence))),
        debug=_env_bool("RAGQNA_DEBUG", bool(app_raw.get("debug", AppConfig.debug))),
    )
    return JobRagConfig(neo4j=neo4j, ollama=ollama, milvus=milvus, embedding=embedding, retrieval=retrieval, app=app)


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged
