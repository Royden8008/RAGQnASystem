# 实习岗位匹配知识图谱 RAG 运行文档

本文档对应新改造的岗位匹配版本：Neo4j 图谱检索 + Milvus 向量检索 + LangGraph 流程 + 答案证据引用 + 评估模块。

## 1. 环境准备

进入项目目录：

```powershell
cd /d D:\yanjiusheng\LLM\RAGQnASystem\RAGQnASystem-main
```

如果新增依赖还没有装进 `RAGQnASystem` 环境，先执行：

```powershell
D:\anaconda3\envs\RAGQnASystem\python.exe -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
```

当前代码即使没有 `pymilvus` 或 Milvus 未启动，也会用本地 JSON 做临时回退，但那只是为了页面不崩。正式展示时应使用 Milvus。

当前向量模型使用 `BAAI/bge-small-zh-v1.5`，依赖 `sentence-transformers`。模型已经下载到本机缓存，配置中 `local_files_only: true` 表示启动和检索时优先使用本地模型文件。

## 2. 配置文件

主要配置在：

```text
config\job_rag.yaml
```

关键项：

```yaml
neo4j:
  uri: http://localhost:7474
  user: neo4j
  password: your_neo4j_password

ollama:
  model: deepseek-r1:7b

milvus:
  host: 127.0.0.1
  port: "19530"
  collection: job_rag_docs
  embedding_dim: 512

embedding:
  provider: sentence_transformers
  model: BAAI/bge-small-zh-v1.5
  device: cpu
  local_files_only: true

retrieval:
  use_graph: true
  use_vector: true
  top_k: 5
```

为了避免把本机密码提交到 GitHub，真实密码放在已被 `.gitignore` 忽略的本地文件：

```text
config\job_rag.local.yaml
```

也可以用环境变量覆盖，例如：

```powershell
set RAGQNA_OLLAMA_MODEL=deepseek-r1:7b
set RAGQNA_MILVUS_PORT=19530
```

## 3. 第一次初始化数据

先启动 Neo4j 和 Milvus：

```powershell
docker start ragqna-neo4j
docker start milvus-etcd milvus-minio milvus-standalone
```

构建岗位知识图谱：

```powershell
D:\anaconda3\envs\RAGQnASystem\python.exe build_job_graph.py
```

如果需要清空 Neo4j 后只保留岗位图谱：

```powershell
D:\anaconda3\envs\RAGQnASystem\python.exe reset_job_graph.py
```

构建 Milvus 向量索引：

```powershell
D:\anaconda3\envs\RAGQnASystem\python.exe build_milvus_index.py
```

也可以双击：

```text
初始化岗位RAG数据.bat
```

初始化数据来源：

```text
data\job_rag\graph_seed.json
data\job_rag\vector_docs.jsonl
```

## 4. 启动系统

双击：

```text
启动系统.bat
```

它会依次启动：

1. Neo4j：`ragqna-neo4j`
2. Milvus：`milvus-etcd`、`milvus-minio`、`milvus-standalone`
3. Ollama：`E:\ollama\ollama.exe serve`
4. Streamlit：`login.py`

浏览器打开：

```text
http://127.0.0.1:8501
```

默认账号仍然是：

```text
用户名：admin
密码：admin123
```

## 5. 关闭系统

双击：

```text
关闭系统.bat
```

它会关闭 Streamlit、Ollama、Neo4j 和 Milvus 容器。

## 6. 再次启动

如果已经初始化过图谱和向量索引，下一次只需要：

```text
启动系统.bat
```

只有当你修改了下面两个文件后，才需要重新初始化：

```text
data\job_rag\graph_seed.json
data\job_rag\vector_docs.jsonl
```

## 7. 测试问题

可以在页面里问：

```text
RAG实习生需要哪些技能
学LangGraph前要先学什么
我缺哪些技能
这个项目怎么体现混合RAG
RAG项目应该怎么评估
```

回答下方会显示：

```text
意图
证据数
延迟
证据引用
运行告警
```

如果 Milvus 没有启动或 `pymilvus` 没装，运行告警里会提示，并临时使用本地 JSON 回退。

## 8. 评估模块

测试集：

```text
evals\job_eval_cases.csv
```

不调用 Ollama、只评估流程和检索：

```powershell
D:\anaconda3\envs\RAGQnASystem\python.exe evals\run_job_evals.py --no-llm
```

调用 Ollama 生成最终答案：

```powershell
D:\anaconda3\envs\RAGQnASystem\python.exe evals\run_job_evals.py
```

评估结果会写入：

```text
evals\job_eval_report.json
```

目前指标包括：

```text
Entity Accuracy
Intent Accuracy
Graph Recall@K
Vector Recall@K
Answer Keyword Hit Rate
Average Latency
```
