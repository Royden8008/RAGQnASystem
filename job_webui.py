from __future__ import annotations

import json

import streamlit as st

from job_config import load_config
from job_rag_pipeline import run_job_rag


EXAMPLE_QUESTIONS = [
    "RAG实习生需要哪些技能",
    "学LangGraph前要先学什么",
    "我缺哪些技能",
    "这个项目怎么体现混合RAG",
    "RAG项目应该怎么评估",
]


def main(admin: bool = False, username: str = "") -> None:
    base_config = load_config()
    config = _sidebar_config(base_config, admin=admin, username=username)

    st.title("实习岗位匹配知识图谱 RAG")
    st.caption("图谱检索 + Milvus 向量检索 + LangGraph 流程 + 答案证据引用")

    tab_chat, tab_status = st.tabs(["问答", "配置与数据"])
    with tab_chat:
        _chat_panel(config)
    with tab_status:
        _status_panel(config)


def _sidebar_config(config, admin: bool, username: str):
    with st.sidebar:
        st.header("运行配置")
        if username:
            st.caption(f"当前用户：{username}")
        st.text_input("Ollama 模型", value=config.ollama.model, key="job_ollama_model")
        config.ollama.model = st.session_state["job_ollama_model"]
        config.ollama.enabled = st.checkbox("启用 Ollama 生成", value=config.ollama.enabled)
        config.retrieval.use_graph = st.checkbox("启用 Neo4j 图谱检索", value=config.retrieval.use_graph)
        config.retrieval.use_vector = st.checkbox("启用 Milvus 向量检索", value=config.retrieval.use_vector)
        config.retrieval.top_k = st.slider("Top K", min_value=1, max_value=10, value=config.retrieval.top_k)
        config.app.debug = st.checkbox("显示调试信息", value=config.app.debug)
        if st.button("清空当前聊天"):
            st.session_state["job_messages"] = []
            st.rerun()
        if admin:
            st.caption("管理员模式已启用")
    return config


def _chat_panel(config) -> None:
    if "job_messages" not in st.session_state:
        st.session_state["job_messages"] = []

    cols = st.columns(len(EXAMPLE_QUESTIONS))
    for col, question in zip(cols, EXAMPLE_QUESTIONS):
        if col.button(question, use_container_width=True):
            _run_question(question, config)

    for message in st.session_state["job_messages"]:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            if message["role"] == "assistant":
                _render_result_meta(message)

    prompt = st.chat_input("问岗位技能、学习路径、技能差距、项目优化或评估指标")
    if prompt:
        _run_question(prompt, config)
        st.rerun()


def _run_question(question: str, config) -> None:
    st.session_state["job_messages"].append({"role": "user", "content": question})
    with st.spinner("正在进行实体识别、意图识别和混合检索..."):
        result = run_job_rag(question, config=config)
    st.session_state["job_messages"].append(
        {
            "role": "assistant",
            "content": result.get("answer", ""),
            "entities": result.get("entities", {}),
            "intent": result.get("intent", ""),
            "evidence": result.get("evidence", []),
            "warnings": result.get("warnings", []),
            "latency_ms": result.get("latency_ms", 0),
        }
    )


def _render_result_meta(message: dict) -> None:
    evidence = message.get("evidence", [])
    warnings = message.get("warnings", [])
    cols = st.columns(3)
    cols[0].metric("意图", message.get("intent") or "未知")
    cols[1].metric("证据数", len(evidence))
    cols[2].metric("延迟", f"{message.get('latency_ms', 0)} ms")

    with st.expander("证据引用", expanded=False):
        if not evidence:
            st.info("没有检索到证据。")
        for index, item in enumerate(evidence, start=1):
            st.markdown(f"**[{index}] {item.get('source_type')} | score={item.get('score')}**")
            st.write(item.get("text"))
            if item.get("metadata"):
                st.caption(json.dumps(item["metadata"], ensure_ascii=False))
    if warnings:
        with st.expander("运行告警", expanded=False):
            for warning in warnings:
                st.warning(warning)


def _status_panel(config) -> None:
    st.subheader("当前配置")
    st.code(
        json.dumps(
            {
                "neo4j": {
                    "uri": config.neo4j.uri,
                    "user": config.neo4j.user,
                    "database": config.neo4j.database,
                },
                "ollama": {
                    "enabled": config.ollama.enabled,
                    "host": config.ollama.host,
                    "model": config.ollama.model,
                },
                "milvus": {
                    "host": config.milvus.host,
                    "port": config.milvus.port,
                    "collection": config.milvus.collection,
                    "embedding_dim": config.milvus.embedding_dim,
                },
                "embedding": {
                    "provider": config.embedding.provider,
                    "model": config.embedding.model,
                    "device": config.embedding.device,
                    "local_files_only": config.embedding.local_files_only,
                },
                "retrieval": {
                    "use_graph": config.retrieval.use_graph,
                    "use_vector": config.retrieval.use_vector,
                    "top_k": config.retrieval.top_k,
                },
            },
            ensure_ascii=False,
            indent=2,
        ),
        language="json",
    )
    st.subheader("初始化命令")
    st.code("python build_job_graph.py", language="powershell")
    st.code("python build_milvus_index.py", language="powershell")
    st.subheader("评估命令")
    st.code("python evals\\run_job_evals.py --no-llm", language="powershell")
