from __future__ import annotations

import json
import socket
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from job_config import PROJECT_ROOT, JobRagConfig, load_config


JOB_LABELS = ["Position", "Skill", "Project", "Candidate"]
DEFAULT_SEED_PATH = PROJECT_ROOT / "data" / "job_rag" / "graph_seed.json"


def _load_seed(seed_path: str | Path | None = None) -> dict[str, Any]:
    path = Path(seed_path) if seed_path else DEFAULT_SEED_PATH
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def _connect_graph(config: JobRagConfig):
    try:
        from py2neo import Graph
    except Exception as exc:  # pragma: no cover - depends on runtime env
        raise RuntimeError("py2neo 未安装，无法连接 Neo4j") from exc
    _assert_port_open(config.neo4j.uri)
    return Graph(config.neo4j.uri, auth=(config.neo4j.user, config.neo4j.password), name=config.neo4j.database)


def _assert_port_open(uri: str) -> None:
    parsed = urlparse(uri)
    host = parsed.hostname or "localhost"
    if parsed.port:
        port = parsed.port
    elif parsed.scheme in {"http", "https"}:
        port = 7474
    else:
        port = 7687
    try:
        with socket.create_connection((host, port), timeout=0.5):
            return
    except OSError as exc:
        raise RuntimeError(f"无法连接 {host}:{port}，请先启动 Neo4j 容器 ragqna-neo4j") from exc


def build_job_graph(config: JobRagConfig | None = None, seed_path: str | Path | None = None) -> dict[str, int]:
    config = config or load_config()
    seed = _load_seed(seed_path)
    graph = _connect_graph(config)

    from py2neo import Node, Relationship

    graph.run(
        """
        MATCH (n)
        WHERE any(label IN labels(n) WHERE label IN $labels)
        DETACH DELETE n
        """,
        labels=JOB_LABELS,
    )

    nodes: dict[tuple[str, str], Any] = {}

    def merge_node(label: str, name: str, **props: Any) -> Any:
        node = Node(label, name=name, **props)
        graph.merge(node, label, "name")
        for key, value in props.items():
            node[key] = value
        graph.push(node)
        nodes[(label, name)] = node
        return node

    for position in seed.get("positions", []):
        merge_node("Position", position["name"], aliases=position.get("aliases", []), level=position.get("level", ""), description=position.get("description", ""))
    for skill in seed.get("skills", []):
        merge_node("Skill", skill["name"], category=skill.get("category", ""), description=skill.get("description", ""))
    for project in seed.get("projects", []):
        merge_node("Project", project["name"], description=project.get("description", ""))

    candidate = seed.get("candidate", {})
    if candidate:
        merge_node("Candidate", candidate.get("name", "我"), target_position=candidate.get("target_position", ""))

    relation_count = 0
    for row in seed.get("relations", []):
        head = nodes.get((row["head_label"], row["head"]))
        tail = nodes.get((row["tail_label"], row["tail"]))
        if head is None or tail is None:
            continue
        rel = Relationship(head, row["rel"], tail, evidence=row.get("evidence", ""), source="graph_seed")
        graph.create(rel)
        relation_count += 1

    return {
        "positions": len(seed.get("positions", [])),
        "skills": len(seed.get("skills", [])),
        "projects": len(seed.get("projects", [])),
        "candidates": 1 if candidate else 0,
        "relationships": relation_count,
    }


class JobGraphRetriever:
    def __init__(self, config: JobRagConfig | None = None):
        self.config = config or load_config()

    def retrieve(self, query: str, entities: dict[str, Any], intent: str, top_k: int | None = None) -> tuple[list[dict[str, Any]], list[str]]:
        if not self.config.retrieval.use_graph:
            return [], []
        top_k = top_k or self.config.retrieval.top_k
        warnings: list[str] = []
        try:
            graph = _connect_graph(self.config)
        except Exception as exc:
            return [], [f"Neo4j 图谱检索不可用：{exc}"]

        evidence: list[dict[str, Any]] = []
        positions = entities.get("positions") or []
        skills = entities.get("skills") or []
        projects = entities.get("projects") or []
        candidate = entities.get("candidate")

        try:
            if candidate or intent == "查询技能差距":
                evidence.extend(self._candidate_gap(graph, top_k))
            for position in positions:
                evidence.extend(self._position_neighbors(graph, position, top_k))
            for skill in skills:
                evidence.extend(self._skill_neighbors(graph, skill, top_k))
            for project in projects:
                evidence.extend(self._project_neighbors(graph, project, top_k))
            if not evidence and "rag" in query.lower():
                evidence.extend(self._position_neighbors(graph, "RAG实习生", top_k))
        except Exception as exc:
            warnings.append(f"Neo4j 查询失败：{exc}")

        return _dedupe_evidence(evidence)[:top_k], warnings

    def _position_neighbors(self, graph: Any, position: str, top_k: int) -> list[dict[str, Any]]:
        rows = graph.run(
            """
            MATCH (p:Position {name: $name})-[r]->(n)
            RETURN p.name AS head, type(r) AS rel, n.name AS tail, labels(n) AS tail_labels,
                   coalesce(r.evidence, n.description, '') AS evidence
            LIMIT $limit
            """,
            name=position,
            limit=top_k,
        ).data()
        return [_graph_evidence(row) for row in rows]

    def _skill_neighbors(self, graph: Any, skill: str, top_k: int) -> list[dict[str, Any]]:
        rows = graph.run(
            """
            MATCH (s:Skill {name: $name})-[r]-(n)
            RETURN s.name AS head, type(r) AS rel, n.name AS tail, labels(n) AS tail_labels,
                   coalesce(r.evidence, n.description, '') AS evidence
            LIMIT $limit
            """,
            name=skill,
            limit=top_k,
        ).data()
        return [_graph_evidence(row) for row in rows]

    def _project_neighbors(self, graph: Any, project: str, top_k: int) -> list[dict[str, Any]]:
        rows = graph.run(
            """
            MATCH (p:Project {name: $name})-[r]->(n)
            RETURN p.name AS head, type(r) AS rel, n.name AS tail, labels(n) AS tail_labels,
                   coalesce(r.evidence, n.description, '') AS evidence
            LIMIT $limit
            """,
            name=project,
            limit=top_k,
        ).data()
        return [_graph_evidence(row) for row in rows]

    def _candidate_gap(self, graph: Any, top_k: int) -> list[dict[str, Any]]:
        rows = graph.run(
            """
            MATCH (c:Candidate {name: '我'})-[r]->(n)
            WHERE type(r) IN ['TARGET_POSITION', 'HAS_SKILL', 'MISSING_SKILL']
            RETURN c.name AS head, type(r) AS rel, n.name AS tail, labels(n) AS tail_labels,
                   coalesce(r.evidence, n.description, '') AS evidence
            LIMIT $limit
            """,
            limit=top_k,
        ).data()
        return [_graph_evidence(row) for row in rows]


def _graph_evidence(row: dict[str, Any]) -> dict[str, Any]:
    relation_text = f"{row.get('head')} -> {row.get('rel')} -> {row.get('tail')}"
    detail = row.get("evidence") or ""
    text = f"{relation_text}。{detail}" if detail else relation_text
    return {
        "source_type": "graph",
        "text": text,
        "score": 1.0,
        "metadata": {
            "head": row.get("head"),
            "relation": row.get("rel"),
            "tail": row.get("tail"),
            "tail_labels": row.get("tail_labels") or [],
        },
    }


def _dedupe_evidence(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[str] = set()
    result: list[dict[str, Any]] = []
    for item in items:
        key = item.get("text", "")
        if key in seen:
            continue
        seen.add(key)
        result.append(item)
    return result
