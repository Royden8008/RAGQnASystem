from __future__ import annotations

import re
import time
from typing import Any, TypedDict

from job_config import JobRagConfig, load_config
from job_graph import JobGraphRetriever
from job_skill_normalizer import extract_entities, flatten_entities
from job_vector import vector_retrieve


class RagState(TypedDict, total=False):
    query: str
    config: JobRagConfig
    entities: dict[str, Any]
    intent: str
    route: str
    graph_evidence: list[dict[str, Any]]
    vector_evidence: list[dict[str, Any]]
    evidence: list[dict[str, Any]]
    answer: str
    warnings: list[str]
    latency_ms: float


def extract_entity_node(state: RagState) -> RagState:
    return {"entities": extract_entities(state["query"])}


def recognize_intent_node(state: RagState) -> RagState:
    query = state["query"].lower()
    if any(token in query for token in ["缺", "差距", "短板", "补齐", "还要学"]):
        intent = "查询技能差距"
    elif any(token in query for token in ["需要哪些技能", "要求", "技能", "会什么", "jd"]):
        intent = "查询岗位技能"
    elif any(token in query for token in ["前置", "先学", "基础", "学习路线", "怎么学"]):
        intent = "查询前置知识"
    elif any(token in query for token in ["评估", "指标", "测试集", "recall", "命中率"]):
        intent = "查询评估方法"
    elif any(token in query for token in ["项目", "简历", "亮点", "体现", "包装"]):
        intent = "查询项目建议"
    else:
        intent = "开放问答"
    return {"intent": intent}


def route_retrieval_node(state: RagState) -> RagState:
    config = state["config"]
    if config.retrieval.use_graph and config.retrieval.use_vector:
        route = "graph_vector"
    elif config.retrieval.use_graph:
        route = "graph_only"
    elif config.retrieval.use_vector:
        route = "vector_only"
    else:
        route = "fallback"
    return {"route": route}


def graph_retrieval_node(state: RagState) -> RagState:
    config = state["config"]
    evidence, warnings = JobGraphRetriever(config).retrieve(
        state["query"],
        state.get("entities", {}),
        state.get("intent", "开放问答"),
        top_k=config.retrieval.top_k,
    )
    return {"graph_evidence": evidence, "warnings": [*state.get("warnings", []), *warnings]}


def vector_retrieval_node(state: RagState) -> RagState:
    config = state["config"]
    evidence, warnings = vector_retrieve(state["query"], config=config, top_k=config.retrieval.top_k)
    return {"vector_evidence": evidence, "warnings": [*state.get("warnings", []), *warnings]}


def fallback_node(state: RagState) -> RagState:
    text = "当前配置关闭了图谱检索和向量检索，系统没有可用证据。"
    return {"graph_evidence": [], "vector_evidence": [], "warnings": [*state.get("warnings", []), text]}


def merge_context_node(state: RagState) -> RagState:
    graph_items = state.get("graph_evidence", [])
    vector_items = state.get("vector_evidence", [])
    evidence = _dedupe([*graph_items, *vector_items])
    return {"evidence": evidence[: max(1, state["config"].retrieval.top_k * 2)]}


def generate_answer_node(state: RagState) -> RagState:
    config = state["config"]
    evidence = state.get("evidence", [])
    if not evidence:
        return {
            "answer": "我目前没有检索到足够证据。建议先确认 Neo4j 图谱和 Milvus 向量索引是否已经构建，再重新提问。"
        }

    prompt = _build_prompt(
        query=state["query"],
        intent=state.get("intent", "开放问答"),
        entities=state.get("entities", {}),
        evidence=evidence,
    )
    if config.ollama.enabled:
        try:
            import ollama

            response = ollama.generate(
                model=config.ollama.model,
                prompt=prompt,
                options={"temperature": config.ollama.temperature},
            )
            answer = _strip_thinking(response.get("response", ""))
            if answer.strip():
                return {"answer": answer.strip()}
        except Exception as exc:
            warnings = [*state.get("warnings", []), f"Ollama 生成不可用，已使用证据模板回答：{exc}"]
            return {"answer": _template_answer(state["query"], evidence), "warnings": warnings}
    return {"answer": _template_answer(state["query"], evidence)}


def run_job_rag(query: str, config: JobRagConfig | None = None) -> RagState:
    config = config or load_config()
    start = time.perf_counter()
    state: RagState = {"query": query, "config": config, "warnings": []}
    try:
        state = _run_with_langgraph(state)
    except Exception:
        state = _run_sequential(state)
    state["latency_ms"] = round((time.perf_counter() - start) * 1000, 2)
    return state


def _run_sequential(state: RagState) -> RagState:
    for node in [
        extract_entity_node,
        recognize_intent_node,
        route_retrieval_node,
    ]:
        state.update(node(state))

    route = state.get("route", "graph_vector")
    if route in {"graph_vector", "graph_only"}:
        state.update(graph_retrieval_node(state))
    if route in {"graph_vector", "vector_only"}:
        state.update(vector_retrieval_node(state))
    if route == "fallback":
        state.update(fallback_node(state))

    state.update(merge_context_node(state))
    state.update(generate_answer_node(state))
    return state


def _run_with_langgraph(state: RagState) -> RagState:
    from langgraph.graph import END, START, StateGraph

    workflow = StateGraph(RagState)
    workflow.add_node("extract_entity", extract_entity_node)
    workflow.add_node("recognize_intent", recognize_intent_node)
    workflow.add_node("route_retrieval", route_retrieval_node)
    workflow.add_node("graph_retrieval", graph_retrieval_node)
    workflow.add_node("vector_retrieval", vector_retrieval_node)
    workflow.add_node("fallback", fallback_node)
    workflow.add_node("merge_context", merge_context_node)
    workflow.add_node("generate_answer", generate_answer_node)

    workflow.add_edge(START, "extract_entity")
    workflow.add_edge("extract_entity", "recognize_intent")
    workflow.add_edge("recognize_intent", "route_retrieval")
    workflow.add_conditional_edges(
        "route_retrieval",
        lambda s: s.get("route", "graph_vector"),
        {
            "graph_vector": "graph_retrieval",
            "graph_only": "graph_retrieval",
            "vector_only": "vector_retrieval",
            "fallback": "fallback",
        },
    )
    workflow.add_conditional_edges(
        "graph_retrieval",
        lambda s: "vector_retrieval" if s.get("route") == "graph_vector" else "merge_context",
        {"vector_retrieval": "vector_retrieval", "merge_context": "merge_context"},
    )
    workflow.add_edge("vector_retrieval", "merge_context")
    workflow.add_edge("fallback", "merge_context")
    workflow.add_edge("merge_context", "generate_answer")
    workflow.add_edge("generate_answer", END)
    app = workflow.compile()
    return app.invoke(state)


def _build_prompt(query: str, intent: str, entities: dict[str, Any], evidence: list[dict[str, Any]]) -> str:
    entity_text = "、".join(flatten_entities(entities)) or "未识别到明确实体"
    evidence_text = "\n".join(
        f"[{index}] ({item.get('source_type')}, score={item.get('score')}) {item.get('text')}"
        for index, item in enumerate(evidence, start=1)
    )
    return f"""你是“实习岗位匹配知识图谱 RAG”助手。
你的任务是根据证据回答用户关于 RAG、Agent、LLM 实习岗位、技能差距和项目优化的问题。
要求：
1. 只能基于证据回答，不要编造不存在的公司、岗位或经历。
2. 回答要具体，尽量给出下一步行动建议。
3. 最后必须列出“证据引用”，引用格式为 [1]、[2]。

用户问题：{query}
识别实体：{entity_text}
识别意图：{intent}

证据：
{evidence_text}

请输出：
回答：
...

证据引用：
[1] ...
"""


def _template_answer(query: str, evidence: list[dict[str, Any]]) -> str:
    points = []
    for item in evidence[:5]:
        text = item.get("text", "")
        if "：" in text:
            text = text.split("：", 1)[-1]
        points.append(text.rstrip("。"))
    answer = "；".join(points)
    citations = "\n".join(f"[{idx}] {item.get('source_type')}：{item.get('text')}" for idx, item in enumerate(evidence[:5], start=1))
    return f"回答：\n针对“{query}”，当前证据显示：{answer}。\n\n证据引用：\n{citations}"


def _strip_thinking(text: str) -> str:
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL | re.IGNORECASE)
    return text.strip()


def _dedupe(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[str] = set()
    result: list[dict[str, Any]] = []
    for item in items:
        key = item.get("text", "")
        if key in seen:
            continue
        seen.add(key)
        result.append(item)
    return result
