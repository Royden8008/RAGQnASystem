from __future__ import annotations

import re
from functools import lru_cache


SKILL_SYNONYMS: dict[str, list[str]] = {
    "Python": ["python", "python3", "py"],
    "RAG": ["rag", "检索增强生成", "检索增强", "知识库问答"],
    "Agent": ["agent", "智能体", "ai agent"],
    "LangChain": ["langchain", "lang chain"],
    "LangGraph": ["langgraph", "lang graph"],
    "Neo4j": ["neo4j", "知识图谱", "图数据库", "graph database"],
    "Milvus": ["milvus"],
    "Chroma": ["chroma", "chromadb"],
    "FAISS": ["faiss"],
    "向量数据库": ["向量数据库", "vector database", "vector db", "向量检索"],
    "Prompt Engineering": ["prompt engineering", "prompt", "提示词", "提示词工程"],
    "Docker": ["docker", "容器"],
    "FastAPI": ["fastapi", "fast api"],
    "Streamlit": ["streamlit"],
    "Ollama": ["ollama"],
    "RAG评估": ["rag评估", "ragas", "评估模块", "召回率", "关键词命中率", "recall@k"],
    "function calling": ["function calling", "tool use", "工具调用"],
    "ReAct": ["react"],
    "Embedding": ["embedding", "embeddings", "嵌入", "向量化"],
}


POSITION_ALIASES: dict[str, list[str]] = {
    "RAG实习生": ["rag实习生", "rag实习", "rag工程实习生", "rag开发实习生"],
    "Agent实习生": ["agent实习生", "智能体实习生", "ai agent实习生"],
    "LLM应用开发实习生": ["llm应用开发实习生", "大模型应用实习生", "llm开发实习生"],
}


PROJECT_ALIASES: dict[str, list[str]] = {
    "实习岗位匹配知识图谱RAG": ["实习岗位匹配知识图谱rag", "岗位匹配rag", "混合rag项目", "这个项目"],
    "评估模块": ["评估", "评估模块", "评估指标", "测试集", "recall@k", "关键词命中率"],
}


def _normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def _contains_alias(text_norm: str, alias_norm: str) -> bool:
    if not alias_norm:
        return False
    if re.fullmatch(r"[a-z0-9_+\-./#]+", alias_norm):
        pattern = rf"(?<![a-z0-9_+\-./#]){re.escape(alias_norm)}(?![a-z0-9_+\-./#])"
        return re.search(pattern, text_norm) is not None
    return alias_norm in text_norm


@lru_cache(maxsize=1)
def _alias_rows() -> tuple[tuple[str, str], ...]:
    rows: list[tuple[str, str]] = []
    for canonical, aliases in SKILL_SYNONYMS.items():
        rows.append((canonical, _normalize_text(canonical)))
        for alias in aliases:
            rows.append((canonical, _normalize_text(alias)))
    rows.sort(key=lambda item: len(item[1]), reverse=True)
    return tuple(rows)


def canonicalize_skill(skill: str) -> str:
    value = _normalize_text(skill)
    for canonical, alias in _alias_rows():
        if value == alias:
            return canonical
    return skill.strip()


def extract_skills(text: str) -> list[str]:
    text_norm = _normalize_text(text)
    found: list[str] = []
    for canonical, alias in _alias_rows():
        if canonical in found:
            continue
        if _contains_alias(text_norm, alias):
            found.append(canonical)
    return found


def _extract_alias_group(text: str, alias_map: dict[str, list[str]]) -> list[str]:
    text_norm = _normalize_text(text)
    found: list[str] = []
    for canonical, aliases in alias_map.items():
        candidates = [canonical, *aliases]
        if any(_contains_alias(text_norm, _normalize_text(alias)) for alias in candidates):
            found.append(canonical)
    return found


def extract_positions(text: str) -> list[str]:
    return _extract_alias_group(text, POSITION_ALIASES)


def extract_projects(text: str) -> list[str]:
    return _extract_alias_group(text, PROJECT_ALIASES)


def extract_entities(text: str) -> dict[str, list[str] | str | None]:
    candidate = "我" if any(token in text for token in ["我", "自己", "本人"]) else None
    positions = extract_positions(text)
    if candidate and not positions and any(token in text for token in ["缺", "差距", "短板", "补齐", "还要学"]):
        positions.append("RAG实习生")
    return {
        "positions": positions,
        "skills": extract_skills(text),
        "projects": extract_projects(text),
        "candidate": candidate,
    }


def flatten_entities(entities: dict[str, list[str] | str | None]) -> list[str]:
    values: list[str] = []
    for key in ("positions", "skills", "projects"):
        item = entities.get(key)
        if isinstance(item, list):
            values.extend(item)
    candidate = entities.get("candidate")
    if isinstance(candidate, str):
        values.append(candidate)
    return values
