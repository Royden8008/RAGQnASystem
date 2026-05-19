# 实习岗位匹配知识图谱 RAG

这是一个面向 RAG、Agent、LLM 应用实习求职场景的混合 RAG 系统。

系统把岗位、技能、项目、候选人画像建成 Neo4j 知识图谱，同时使用 Milvus 保存岗位 JD、学习路径、项目建议和评估资料的向量索引。用户提问后，系统会通过 LangGraph 编排实体识别、意图识别、图谱检索、向量检索、证据合并和答案生成，最后输出带证据引用的回答。

## 功能

- Neo4j 图谱检索：查询岗位、技能、项目、候选人技能差距等结构化关系。
- Milvus 向量检索：召回岗位 JD、学习路径、项目建议、评估资料等文本证据。
- LangGraph 流程编排：实体识别、意图识别、检索路由、证据合并、答案生成。
- Streamlit 页面：提供可交互问答界面。
- 证据引用：回答下方展示图谱关系和文档片段来源。
- 评估模块：统计 Entity Accuracy、Intent Accuracy、Graph Recall@K、Vector Recall@K、关键词命中率和平均延迟。

## 技术栈与选型说明

### 1. RAG

RAG 是 Retrieval-Augmented Generation，也就是“检索增强生成”。

为什么用：

- 单靠大模型回答容易编造。
- 岗位匹配问题需要结合岗位 JD、技能要求、项目经历和学习路径。
- 先检索证据，再让大模型基于证据回答，可以提升可控性和可信度。

项目中怎么用：

- 用户提问后，系统先从 Neo4j 和 Milvus 检索证据。
- 检索结果会被合并成上下文。
- 最后由 Ollama 本地大模型基于证据生成回答。
- 页面会展示“证据引用”，让用户知道回答来自哪里。

对应文件：

```text
job_rag_pipeline.py
job_graph.py
job_vector.py
```

### 2. Neo4j

Neo4j 是图数据库，适合存储实体和实体之间的关系。

为什么用：

- 岗位匹配中有大量结构化关系，例如：

```text
RAG实习生 -> 需要技能 -> Python
RAG实习生 -> 加分技能 -> Milvus
我 -> 缺失技能 -> LangGraph
项目 -> 使用技能 -> Neo4j
```

- 这些关系用图数据库表达比普通文本更清楚。
- 图谱检索适合回答“某岗位需要什么技能”“我缺哪些技能”“某技术的前置知识是什么”等问题。

项目中怎么用：

- `data/job_rag/graph_seed.json` 保存岗位图谱种子数据。
- `reset_job_graph.py` 会清空 Neo4j 并重新导入岗位图谱。
- `job_graph.py` 根据识别出的实体和意图查询 Neo4j。
- 查询结果会作为 `graph` 类型证据进入最终回答。

对应文件：

```text
data/job_rag/graph_seed.json
job_graph.py
build_job_graph.py
reset_job_graph.py
```

**Neo4j Browser 里的真实知识图谱怎么查看？**

启动 Neo4j：

  docker start ragqna-neo4j

  然后浏览器打开：

  http://localhost:7474

  登录信息：

  用户名：neo4j
  密码：看 config/job_rag.local.yaml 里的 neo4j.password：wei8kang7.long

  进去后可以执行 Cypher 查询，例如：

  MATCH (n)-[r]->(m)
  RETURN n, r, m
  LIMIT 100

  看 RAG实习生 相关子图：

  MATCH p=(:Position {name:"RAG实习生"})-[*1..2]-(x)
  RETURN p
  LIMIT 50

  查看有哪些节点类型：

  MATCH (n)
  RETURN labels(n) AS label, count(n) AS count

  查看有哪些关系类型：

  MATCH ()-[r]->()
  RETURN type(r) AS relation, count(r) AS count

  这个就是你项目里真正的岗位知识图谱，不是模拟图。

### 3. Milvus

Milvus 是向量数据库，用来存储和检索文本向量。

为什么用：

- 图谱适合查结构化关系，但不适合覆盖所有开放问题。
- 岗位 JD、学习建议、项目描述、评估方法通常是长文本。
- 向量检索可以根据语义相似度召回相关文档。
- 用户已经在 Docker 里装好了 Milvus，所以项目直接使用 Milvus，而不是 Chroma。

项目中怎么用：

- `data/job_rag/vector_docs.jsonl` 保存向量检索源文档。
- `build_milvus_index.py` 把文档转成向量并写入 Milvus collection。
- collection 名称是：

```text
job_rag_docs
```

- `job_vector.py` 根据用户问题向 Milvus 查询 Top K 文档。
- 查询结果会作为 `vector` 类型证据进入最终回答。

对应文件：

```text
data/job_rag/vector_docs.jsonl
job_vector.py
build_milvus_index.py
```

### 4. BGE 中文 Embedding

Embedding 是把文本转换成向量的过程。

为什么使用 `BAAI/bge-small-zh-v1.5`：

- 这是常用的中文语义向量模型，适合中文岗位 JD、技能描述和学习路径检索。
- 模型规模相对轻量，可以先用 CPU 跑，不强依赖显卡。
- 比 Hashing 向量更能表达语义相似度，开放问题的召回更稳定。

项目中怎么用：

- `job_vector.py` 里实现了 `SentenceTransformerEmbedder`。
- 它使用 `sentence-transformers` 加载 `BAAI/bge-small-zh-v1.5`。
- 它把问题和文档转成固定 512 维向量，并做归一化。
- Milvus 存储这些向量并执行相似度检索。

当前配置：

```yaml
embedding:
  provider: sentence_transformers
  model: BAAI/bge-small-zh-v1.5
  device: cpu
  local_files_only: true

milvus:
  embedding_dim: 512
```

### 5. LangGraph

LangGraph 是用状态图组织 LLM 应用流程的框架。

为什么用：

- 原项目是普通 Python 函数串联，流程扩展后会变复杂。
- 混合 RAG 需要实体识别、意图识别、检索路由、图谱检索、向量检索、证据合并、答案生成等多个节点。
- LangGraph 能把流程显式表达成状态图，更适合展示工程能力。

项目中怎么用：

`job_rag_pipeline.py` 中定义了状态图节点：

```text
START
  -> extract_entity
  -> recognize_intent
  -> route_retrieval
  -> graph_retrieval
  -> vector_retrieval
  -> merge_context
  -> generate_answer
  -> END
```

如果当前环境没有 LangGraph，代码也保留了顺序执行兜底，避免系统直接不可用。

对应文件：

```text
job_rag_pipeline.py
```

### 6. Ollama

Ollama 用来在本地运行大语言模型。

为什么用：

- 本地部署，不依赖外部 API。
- 适合课程项目、毕业设计、个人求职项目展示。
- 用户已经有 Ollama 和 `deepseek-r1:7b` 模型。

项目中怎么用：

- 检索证据合并后，系统把问题、意图、实体、证据拼成 Prompt。
- 调用 Ollama 生成最终回答。
- 如果 Ollama 不可用，系统会回退为基于证据的模板回答，避免页面崩溃。

对应配置：

```yaml
ollama:
  model: deepseek-r1:7b
```

对应文件：

```text
job_rag_pipeline.py
config/job_rag.yaml
```

### 7. Streamlit

Streamlit 是 Python 快速 Web 应用框架。

为什么用：

- 开发成本低，适合快速做可交互 Demo。
- 对 RAG 项目来说，能快速展示输入问题、回答、证据、告警和评估结果。
- 原项目本身也使用 Streamlit，继续使用可以减少迁移成本。

项目中怎么用：

- `login.py` 负责登录和注册。
- `job_webui.py` 负责岗位 RAG 问答页面。
- 页面侧边栏可以切换检索开关、Top K、Ollama 模型。
- 回答区域展示答案、意图、证据数、延迟和证据引用。

对应文件：

```text
login.py
job_webui.py
user_data_storage.py
```

### 8. Docker

Docker 用来运行 Neo4j 和 Milvus 等基础服务。

为什么用：

- Neo4j、Milvus、MinIO、etcd 这类服务手动安装较麻烦。
- Docker 启动和关闭更方便。
- 环境更容易复现。

项目中怎么用：

- Neo4j 容器名：

```text
ragqna-neo4j
```

- Milvus 相关容器：

```text
milvus-etcd
milvus-minio
milvus-standalone
```

- `启动系统.bat` 会启动这些容器。
- `关闭系统.bat` 会关闭这些容器。

### 9. PyYAML 配置文件

PyYAML 用来读取 YAML 配置。

为什么用：

- 不把数据库地址、密码、模型名、Top K 写死在代码里。
- 方便本地调试和 GitHub 提交分离。
- 方便后续切换模型、数据库地址和检索参数。

项目中怎么用：

- 默认配置：

```text
config/job_rag.yaml
```

- 本机私有配置：

```text
config/job_rag.local.yaml
```

`job_rag.local.yaml` 已加入 `.gitignore`，用于保存真实 Neo4j 密码。

对应文件：

```text
job_config.py
config/job_rag.yaml
config/job_rag.local.yaml
```

### 10. 评估模块

评估模块用于量化项目效果。

为什么用：

- 很多 RAG 项目只展示 Demo，没有评估。
- 加入评估可以体现工程完整性。
- 方便后续对比不同 embedding、不同 Top K、不同提示词的效果。

项目中怎么用：

- 测试集在：

```text
evals/job_eval_cases.csv
```

- 评估脚本：

```text
evals/run_job_evals.py
```

- 当前指标：

```text
Entity Accuracy
Intent Accuracy
Graph Recall@K
Vector Recall@K
Answer Keyword Hit Rate
Average Latency
```

运行命令：

```powershell
D:\anaconda3\envs\RAGQnASystem\python.exe evals\run_job_evals.py --no-llm
```

## 目录说明

```text
config/job_rag.yaml          项目默认配置
config/job_rag.local.yaml    本机私有配置，已加入 .gitignore
data/job_rag/graph_seed.json 岗位知识图谱种子数据
data/job_rag/vector_docs.jsonl Milvus 向量文档数据
job_rag_pipeline.py          LangGraph 混合 RAG 主流程
job_graph.py                 Neo4j 图谱构建和检索
job_vector.py                Milvus 向量索引构建和检索
job_webui.py                 Streamlit 页面
evals/run_job_evals.py       评估脚本
```

## 1. 进入项目目录

```powershell
cd /d D:\yanjiusheng\LLM\RAGQnASystem\RAGQnASystem-main
```

## 2. 安装依赖

使用已经创建好的 Conda 环境 `RAGQnASystem`：

```powershell
D:\anaconda3\envs\RAGQnASystem\python.exe -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
```

当前核心依赖包括：

```text
streamlit
ollama
py2neo
pymilvus
PyYAML
langgraph
sentence-transformers
```

当前项目已经把 `BAAI/bge-small-zh-v1.5` 下载到本机 HuggingFace 缓存，并在 `config/job_rag.yaml` 里设置了 `local_files_only: true`，后续启动时会优先使用本地模型文件，避免反复联网检查。

## 3. 检查配置

默认配置文件：

```text
config/job_rag.yaml
```

本机私有配置文件：

```text
config/job_rag.local.yaml
```

`job_rag.local.yaml` 用来保存本机 Neo4j 密码等不适合提交到 GitHub 的配置。示例：

```yaml
neo4j:
  password: your_neo4j_password
```

如果你的 Neo4j 密码不是当前本机配置里的值，需要修改 `config/job_rag.local.yaml`。

## 4. 启动基础服务

项目需要 Neo4j、Milvus 和 Ollama。

启动 Neo4j：

```powershell
docker start ragqna-neo4j
```

启动 Milvus：

```powershell
docker start milvus-etcd milvus-minio milvus-standalone
```

启动 Ollama：

```powershell
E:\ollama\ollama.exe serve
```

如果你已经打开 Ollama 桌面软件，一般也可以，不一定必须手动执行 `serve`。

## 5. 第一次初始化数据

第一次运行，或者你修改了 `data/job_rag` 里的数据后，需要重建 Neo4j 图谱和 Milvus 索引。

清空 Neo4j 并只重建岗位图谱：

```powershell
D:\anaconda3\envs\RAGQnASystem\python.exe reset_job_graph.py
```

构建 Milvus 向量索引：

```powershell
D:\anaconda3\envs\RAGQnASystem\python.exe build_milvus_index.py
```

成功时会看到类似结果：

```json
{
  "collection": "job_rag_docs",
  "documents": 8,
  "embedding_provider": "sentence_transformers",
  "embedding_model": "BAAI/bge-small-zh-v1.5",
  "embedding_dim": 512
}
```

也可以直接双击：

```text
初始化岗位RAG数据.bat
```

## 6. 启动系统

推荐直接双击：

```text
启动系统.bat
```

它会依次启动：

```text
Neo4j
Milvus
Ollama
Streamlit 页面
```

启动后浏览器访问：

```text
http://127.0.0.1:8501
```

默认登录账号：

```text
用户名：admin
密码：admin123
```

也可以手动启动页面：

```powershell
D:\anaconda3\envs\RAGQnASystem\Scripts\streamlit.exe run login.py
```

## 7. 测试问题

页面里可以直接问：

```text
RAG实习生需要哪些技能
学LangGraph前要先学什么
我缺哪些技能
这个项目怎么体现混合RAG
RAG项目应该怎么评估
```

回答页面会展示：

```text
意图
证据数
响应延迟
证据引用
运行告警
```

如果 Milvus 没有启动或 `pymilvus` 没安装，系统会临时使用本地 JSON 向量回退，但正式展示建议使用 Milvus。

## 8. 关闭系统

推荐直接双击：

```text
关闭系统.bat
```

它会关闭：

```text
Streamlit
Ollama
Neo4j
Milvus
```

## 9. 再次启动

如果没有修改 `data/job_rag/graph_seed.json` 或 `data/job_rag/vector_docs.jsonl`，再次启动只需要：

```text
启动系统.bat
```

不需要重复初始化数据。

如果修改了岗位图谱或向量文档，再执行：

```text
初始化岗位RAG数据.bat
```

## 10. 评估

评估测试集：

```text
evals/job_eval_cases.csv
```

不调用 Ollama，只评估识别和检索：

```powershell
D:\anaconda3\envs\RAGQnASystem\python.exe evals\run_job_evals.py --no-llm
```

调用 Ollama 生成最终答案：

```powershell
D:\anaconda3\envs\RAGQnASystem\python.exe evals\run_job_evals.py
```

评估报告输出到：

```text
evals/job_eval_report.json
```

当前评估指标：

```text
Entity Accuracy
Intent Accuracy
Graph Recall@K
Vector Recall@K
Answer Keyword Hit Rate
Average Latency
```

## 11. 后续完善方向

当前项目已经完成了岗位知识图谱、Milvus 向量检索、LangGraph 流程、证据引用和基础评估。后续如果继续完善，建议按下面优先级推进。

### 1. 补充真实岗位和个人数据

当前 `data/job_rag/graph_seed.json` 和 `data/job_rag/vector_docs.jsonl` 还是小型种子数据，适合演示，但数据量不够真实。

可以补充：

- RAG / Agent / LLM 应用实习岗位 JD
- 你的简历项目经历
- RAG、LangGraph、Milvus、Agent 学习笔记
- 面试题和参考答案
- 公司岗位要求和技能关键词

提升效果：

- 回答更贴近真实求职场景。
- 技能差距分析更准确。
- 项目从 Demo 更接近真实应用。

### 2. 扩展或对比 Embedding 模型

当前项目已经使用 `BAAI/bge-small-zh-v1.5`，比原来的 Hashing 向量更适合中文语义检索。

后续可以继续对比：

```text
bge-m3
m3e-base
text2vec-base-chinese
```

提升效果：

- 形成不同 embedding 模型的实验对比。
- 判断是否需要更强的多语言或长文本 embedding。
- 让项目评估更完整。

### 3. 强化知识图谱结构

当前图谱已经包含岗位、技能、项目、候选人，但还可以继续细化。

可以扩展关系：

```text
岗位 -> 要求技能
岗位 -> 加分技能
岗位 -> 常见任务
岗位 -> 面试重点
技能 -> 前置技能
技能 -> 推荐学习资料
技能 -> 推荐项目
项目 -> 使用技术
项目 -> 证明能力
我 -> 已掌握技能
我 -> 缺失技能
我 -> 目标岗位
```

可以支持的问题：

```text
我离 RAG 实习生还差什么？
我这个项目能证明哪些能力？
学 LangGraph 前要先补什么？
哪个项目最适合写进简历？
```

提升效果：

- 图谱检索能力更强。
- 岗位匹配和技能差距分析更具体。
- 项目结构更有知识图谱特色。

### 4. 丰富 LangGraph 工作流

当前已经使用 LangGraph 编排基础混合 RAG 流程，后续可以增加更多节点。

可以新增：

```text
query_rewrite        问题改写
retrieve_graph       图谱检索
retrieve_vector      向量检索
rerank_evidence      证据重排
verify_evidence      证据校验
generate_answer      生成回答
self_check           答案自检
```

提升效果：

- 流程更可控。
- 能展示更强的 Agent / RAG 工程能力。
- 后续方便做节点级评估和调试。

### 5. 增加岗位 JD 与简历匹配页面

这是最贴合求职场景的增强方向。

可以新增一个页面：

```text
输入岗位 JD
输入我的简历 / 项目经历
系统输出：
1. 匹配度
2. 已满足技能
3. 缺失技能
4. 推荐补充项目
5. 简历修改建议
6. 面试准备重点
```

提升效果：

- 项目从问答系统升级为岗位匹配助手。
- 更适合写进简历和面试展示。
- 可以复用图谱检索、向量检索和证据引用能力。

### 6. 扩大评估模块

当前评估集较小，后续可以扩展到 20 到 50 条问题。

可以新增指标：

- 证据引用准确率
- 答案人工评分
- 不同 embedding 模型对比
- 不同 Top K 对比
- Ollama 不同模型对比
- 平均响应时间和 P95 延迟

可以形成对比表：

```text
配置              Entity Acc  Intent Acc  Graph Recall  Vector Recall  Avg Latency
Hashing+Milvus    1.00        1.00        0.65          0.95           800ms
BGE+Milvus        1.00        1.00        0.65          1.00           4553ms
```

提升效果：

- 项目不只是展示效果，而是有可量化评估。
- 更像完整工程项目。
- 方便后续优化时对比效果。

### 7. 优化 Streamlit 页面

当前页面已经能问答，后续可以拆成多个功能 Tab。

可以设计为：

```text
问答助手
岗位 JD 分析
简历匹配
技能差距分析
项目优化建议
评估面板
系统配置
```

提升效果：

- 使用体验更完整。
- 展示时更直观。
- 方便把不同功能模块分开展示。

### 8. 工程化部署与项目展示

后续可以补充：

- `docker-compose.yml`
- `.env.example`
- 单元测试
- 日志文件
- 更清晰的异常处理
- GitHub README 截图
- 系统架构图
- Demo 示例问题
- 简历项目描述模板

提升效果：

- 项目更容易复现。
- GitHub 展示更完整。
- 面试时更容易讲清楚项目架构和工程细节。

### 推荐优先级

建议下一步按这个顺序做：

```text
1. 补真实岗位 JD 和个人简历数据
2. 做“岗位 JD + 简历匹配”页面
3. 扩大评估集
4. 加证据重排和答案自检节点
5. 对比 bge-m3、m3e-base 等 embedding
6. 优化页面和 README 展示
```

这些改进最贴合 RAG / Agent 实习求职目标，也最容易体现项目价值。

## 12. 常见问题

### Neo4j 连接失败

先检查容器是否启动：

```powershell
docker ps --filter "name=ragqna-neo4j"
```

如果没启动：

```powershell
docker start ragqna-neo4j
```

再确认 `config/job_rag.local.yaml` 里的密码是否正确。

### Milvus 检索不可用

先检查 Milvus 容器：

```powershell
docker ps --filter "name=milvus"
```

如果没启动：

```powershell
docker start milvus-etcd milvus-minio milvus-standalone
```

然后重建向量索引：

```powershell
D:\anaconda3\envs\RAGQnASystem\python.exe build_milvus_index.py
```

### Ollama 生成失败

先确认 Ollama 服务已启动，并且本机有对应模型：

```powershell
E:\ollama\ollama.exe list
```

如果模型名不同，修改：

```text
config/job_rag.yaml
```

或在页面侧边栏里修改 Ollama 模型名。
