# 实习岗位匹配知识图谱 RAG 项目复盘

本文档记录本项目从原始 RAGQnASystem 复现，到改造成“实习岗位匹配知识图谱 RAG”，再到清理旧医疗内容的完整过程。内容包括做了什么、执行过什么命令、遇到什么问题、原因是什么、如何解决、当前结果如何。

## 1. 项目目标变化

原项目是医疗知识图谱问答系统，主要流程是：

```text
用户问题
  -> 医疗实体识别
  -> 意图识别
  -> Neo4j 医疗知识图谱查询
  -> 大模型生成回答
```

改造目标是把场景换成：

```text
实习岗位匹配知识图谱 RAG
```

新目标包括：

- 从医疗问答改为 RAG、Agent、LLM 应用实习岗位匹配。
- 加入 Neo4j 图谱检索。
- 加入 Milvus 向量检索。
- 做“图谱检索 + 向量检索”的混合 RAG。
- 用 LangGraph 重构流程。
- 输出答案时展示证据引用。
- 增加评估模块，不能只做 Demo。
- 把 Neo4j、Milvus、Ollama 等硬编码配置改成工程化配置。
- 清理与岗位 RAG 无关的旧医疗文件。

## 2. 最终项目结构

当前核心文件如下：

```text
config/job_rag.yaml
config/job_rag.local.yaml
data/job_rag/graph_seed.json
data/job_rag/vector_docs.jsonl
job_config.py
job_skill_normalizer.py
job_graph.py
job_vector.py
job_rag_pipeline.py
job_webui.py
login.py
build_job_graph.py
build_milvus_index.py
reset_job_graph.py
evals/job_eval_cases.csv
evals/run_job_evals.py
README.md
JOB_RAG_RUNBOOK.md
启动系统.bat
关闭系统.bat
初始化岗位RAG数据.bat
```

当前系统流程：

```text
用户问题
  -> extract_entity
  -> recognize_intent
  -> route_retrieval
  -> graph_retrieval
  -> vector_retrieval
  -> merge_context
  -> generate_answer
```

## 3. 复现阶段做过的事情

### 3.1 项目下载

最开始尝试从 GitHub 克隆项目，但网络连接 GitHub 不稳定，出现连接中断问题。后来改为用户手动下载项目压缩包并解压。

项目目录：

```text
D:\yanjiusheng\LLM\RAGQnASystem\RAGQnASystem-main
```

### 3.2 创建 Python 环境

使用 Conda 环境：

```text
D:\anaconda3\envs\RAGQnASystem
```

Python 版本：

```text
Python 3.10
```

### 3.3 原项目依赖问题

原项目 `requirements.txt` 里有：

```text
torch==2.2.1+cu118
```

问题：

- 用户电脑显卡环境不适合严格复现 CUDA 版本。
- PyTorch cu118 下载源访问慢，下载容易失败。
- 当前机器更适合 CPU 运行。

处理：

- 没有强制使用 GPU 版本 PyTorch。
- 使用 CPU 版本 PyTorch 完成可运行复现。
- 当时环境里最终可用的是 CPU 版 torch。

### 3.4 Neo4j 复现

使用 Docker 启动 Neo4j：

```powershell
docker start ragqna-neo4j
```

当时原医疗图谱导入后规模大约为：

```text
49266 个节点
302980 条关系
```

后来岗位 RAG 改造后，旧医疗图谱已被清空，只保留岗位图谱。

### 3.5 Ollama 复现

Ollama 路径：

```text
E:\ollama\ollama.exe
```

可用模型：

```text
deepseek-r1:7b
```

启动方式：

```powershell
E:\ollama\ollama.exe serve
```

也解释过：如果用户已经打开 Ollama 桌面软件，通常不一定要手动执行 `serve`，只要本机 `11434` 服务可用即可。

### 3.6 Streamlit 复现

原来启动命令较长：

```powershell
cmd.exe /c start "RAGQnASystem Streamlit" /min "D:\anaconda3\envs\RAGQnASystem\Scripts\streamlit.exe" run login.py --server.address 127.0.0.1 --server.port 8501 --server.headless true --browser.gatherUsageStats false
```

后来写成了批处理脚本，避免每次手动输入长命令。

相关脚本：

```text
启动系统.bat
关闭系统.bat
```

### 3.7 Streamlit 邮箱提示问题

第一次启动 Streamlit 时出现：

```text
Welcome to Streamlit!
Email:
```

原因：

- 这是 Streamlit 第一次运行时的官方 onboarding 提示。
- 不是项目登录账号。
- 不需要输入邮箱和密码。

处理：

增加 `.streamlit/config.toml`，关闭首次运行的邮箱收集提示。

## 4. 原项目运行时遇到的问题

### 4.1 Ollama llama runner 进程终止

用户提问时出现过：

```text
ResponseError: llama runner 进程已终止
```

原因判断：

- 模型推理进程崩溃。
- 可能与显存、内存、模型大小、Ollama 状态有关。
- 用户电脑显卡不强，不适合严格按 README 使用大模型。

当时处理思路：

- 先解释原因，没有直接改代码。
- 建议优先使用已有模型 `deepseek-r1:7b`。
- 后续新岗位 RAG 版本里加入了异常兜底：如果 Ollama 不可用，系统会用检索证据模板生成回答，页面不会直接崩溃。

### 4.2 聊天记录关闭后消失

原因：

- 原 Streamlit 聊天记录主要存在 `st.session_state`。
- 页面关闭后会话状态消失。
- 原项目没有持久化 memory 模块。

当前状态：

- 新岗位 RAG 版本仍以当前会话问答为主。
- 如果后续要做长期记忆，可以增加 SQLite / JSON / Neo4j / Milvus 的聊天记录持久化模块。

## 5. 改造前对 RAG_assistance-main 的分析

用户提供了另一个项目：

```text
D:\yanjiusheng\LLM\RAG_assistance-main
```

分析后发现它适合复用的部分：

- 岗位、JD、简历匹配的业务思路。
- 技能归一化思路。
- 向量检索接口设计。
- 评估脚本组织方式。
- Streamlit 页面组织方式。

不直接复用的部分：

- 它主要使用 Chroma。
- 当前用户已经在 Docker 里安装 Milvus。
- 所以本项目最终使用 Milvus，而不是 Chroma。

最终取舍：

- 复用 RAG_assistance-main 的工程思想。
- 不照搬 Chroma。
- 新写 Milvus 向量检索模块。

## 6. 岗位 RAG 改造内容

### 6.1 新增配置模块

新增：

```text
job_config.py
config/job_rag.yaml
config/job_rag.local.yaml
```

作用：

- 管理 Neo4j 地址、账号、密码。
- 管理 Ollama 模型和 host。
- 管理 Milvus host、port、collection。
- 管理检索开关和 top_k。

`config/job_rag.yaml` 是默认配置，可以提交到 GitHub。

`config/job_rag.local.yaml` 是本机私有配置，已加入 `.gitignore`，用来保存真实 Neo4j 密码。

处理过的问题：

- 最开始配置里直接写了本机 Neo4j 密码。
- 后来考虑到项目要上传 GitHub，把真实密码移到 `job_rag.local.yaml`。
- `.gitignore` 加入：

```text
config/job_rag.local.yaml
tmp_data/*.log
```

### 6.2 新增岗位知识图谱数据

新增：

```text
data/job_rag/graph_seed.json
```

包含：

- 岗位：`RAG实习生`、`Agent实习生`、`LLM应用开发实习生`
- 技能：`Python`、`RAG`、`LangChain`、`LangGraph`、`Neo4j`、`Milvus`、`Prompt Engineering` 等
- 项目：`实习岗位匹配知识图谱RAG`
- 候选人：`我`
- 关系：岗位要求技能、候选人已有技能、候选人缺失技能、项目使用技能等

### 6.3 新增 Neo4j 图谱模块

新增：

```text
job_graph.py
build_job_graph.py
reset_job_graph.py
```

功能：

- 从 `graph_seed.json` 构建岗位知识图谱。
- 查询岗位相关技能。
- 查询技能前置知识。
- 查询候选人技能差距。
- 查询项目和技能关系。

关键命令：

```powershell
D:\anaconda3\envs\RAGQnASystem\python.exe build_job_graph.py
```

后来为了彻底清理旧医疗图谱，又新增：

```powershell
D:\anaconda3\envs\RAGQnASystem\python.exe reset_job_graph.py
```

这个脚本会：

```text
清空 Neo4j
重新导入岗位图谱
```

执行结果：

```text
清理前：49285 个节点，303006 条关系
清理后：18 个节点，26 条关系
```

当前 Neo4j 只保留：

```text
Candidate: 1
Position: 3
Project: 1
Skill: 13
关系: 26
```

### 6.4 新增 Milvus 向量检索模块

新增：

```text
job_vector.py
build_milvus_index.py
data/job_rag/vector_docs.jsonl
```

向量文档包括：

- RAG 实习生岗位 JD
- Agent 实习生岗位 JD
- LLM 应用开发实习生 JD
- LangGraph 学习路径
- 混合 RAG 项目亮点
- RAG 评估指标
- 技能差距建议
- Milvus 接入说明

构建索引命令：

```powershell
D:\anaconda3\envs\RAGQnASystem\python.exe build_milvus_index.py
```

成功结果：

```json
{
  "collection": "job_rag_docs",
  "documents": 8,
  "embedding_provider": "sentence_transformers",
  "embedding_model": "BAAI/bge-small-zh-v1.5",
  "embedding_dim": 512
}
```

### 6.5 向量模型从 HashingEmbedder 升级到 BGE

初版先使用 `HashingEmbedder`，原因是本地网络和模型下载不稳定，能先保证 Milvus 写入、检索和混合 RAG 链路跑通。

后续已经按求职项目展示需求升级为：

```yaml
embedding:
  provider: sentence_transformers
  model: BAAI/bge-small-zh-v1.5
  device: cpu
  local_files_only: true

milvus:
  embedding_dim: 512
```

执行过的关键步骤：

```powershell
D:\anaconda3\envs\RAGQnASystem\python.exe -m pip install "sentence-transformers>=3.0.0,<4.0.0"
$env:HF_ENDPOINT='https://hf-mirror.com'
D:\anaconda3\envs\RAGQnASystem\python.exe build_milvus_index.py
```

升级后的结果：

- BGE 模型加载成功，输出维度为 512。
- Milvus collection `job_rag_docs` 已用 BGE 向量重建。
- `vector_retrieve("RAG实习生需要哪些技能")` 返回 `source_type=vector`，不是 JSON fallback。
- 评估中 `Vector Recall@K` 从 0.95 提升到 1.0。

### 6.6 新增 LangGraph 流程

新增：

```text
job_rag_pipeline.py
```

节点包括：

```text
extract_entity
recognize_intent
route_retrieval
graph_retrieval
vector_retrieval
fallback
merge_context
generate_answer
```

设计：

- 如果安装了 LangGraph，就使用 `StateGraph`。
- 如果 LangGraph 不可用，保留顺序执行兜底。

验证过 LangGraph 路径：

```text
StateGraph 可以编译并执行
```

### 6.7 新增 Streamlit 岗位 RAG 页面

新增：

```text
job_webui.py
```

改造：

```text
login.py -> 从 webui.main 改为 job_webui.main
```

页面能力：

- 侧边栏配置 Ollama 模型。
- 开关 Neo4j 图谱检索。
- 开关 Milvus 向量检索。
- 设置 Top K。
- 展示意图、证据数、延迟。
- 展示证据引用。
- 展示运行告警。

### 6.8 登录模块乱码清理

原来的 `login.py` 和 `user_data_storage.py` 里有乱码中文。

处理：

- 重写 `login.py`。
- 重写 `user_data_storage.py`。
- 保留默认账号：

```text
用户名：admin
密码：admin123
```

## 7. 依赖问题与解决

### 7.1 pymilvus 未安装

第一次构建 Milvus 索引时报错：

```text
ModuleNotFoundError: No module named 'pymilvus'
```

解决：

```powershell
D:\anaconda3\envs\RAGQnASystem\python.exe -m pip install pymilvus PyYAML langgraph -i https://pypi.tuna.tsinghua.edu.cn/simple
```

### 7.2 pymilvus 3.0 导致 protobuf 冲突

安装 `pymilvus` 时默认装到了 3.0.0，并把 protobuf 升级到 7.x。

问题：

```text
streamlit 1.32.2 requires protobuf<5
```

解决：

把 pymilvus 降到 2.x，并把 protobuf 固定回 4.x：

```powershell
D:\anaconda3\envs\RAGQnASystem\python.exe -m pip install "pymilvus>=2.4.0,<3.0.0" "protobuf>=3.20,<5" -i https://pypi.tuna.tsinghua.edu.cn/simple
```

最终版本：

```text
pymilvus 2.5.18
protobuf 4.25.9
```

### 7.3 pip check 剩余问题

当前 `pip check` 仍有一个历史冲突：

```text
wheel 0.46.3 has requirement packaging>=24.0, but you have packaging 23.2.
```

没有处理它的原因：

- 当前 Streamlit 版本对 `packaging` 有兼容要求。
- 这个问题不影响当前项目运行。
- 为避免引入新兼容问题，暂时不改。

## 8. Docker 和服务状态问题

### 8.1 Docker 权限问题

执行：

```powershell
docker ps -a
```

一开始出现：

```text
permission denied while trying to connect to the docker API
```

处理：

- 使用提升权限执行 Docker 命令。
- 后续成功查看容器状态。

### 8.2 容器处于退出状态

当时 Docker 状态：

```text
ragqna-neo4j         Exited
milvus-standalone    Exited
milvus-etcd          Exited
milvus-minio         Exited
```

解决：

```powershell
docker start ragqna-neo4j milvus-etcd milvus-minio milvus-standalone
```

最终状态：

```text
ragqna-neo4j        Up
milvus-standalone   Up healthy
milvus-etcd         Up healthy
milvus-minio        Up healthy
```

## 9. 评估模块

新增：

```text
evals/job_eval_cases.csv
evals/run_job_evals.py
```

测试集字段：

```text
question
expected_entity
expected_intent
expected_answer_keywords
```

示例问题：

```text
学LangGraph前要先学什么
RAG实习生需要哪些技能
我缺哪些技能
这个项目怎么体现混合RAG
RAG项目应该怎么评估
```

评估命令：

```powershell
D:\anaconda3\envs\RAGQnASystem\python.exe evals\run_job_evals.py --no-llm
```

最终评估结果：

```text
case_count: 5
entity_accuracy: 1.0
intent_accuracy: 1.0
graph_recall_at_k: 0.65
vector_recall_at_k: 1.0
answer_keyword_hit_rate: 1.0
avg_latency_ms: 约 4553 ms
```

说明：

- `--no-llm` 不调用 Ollama，只评估识别和检索。
- 这样避免用户电脑被大模型推理拖慢。
- 如果要评估最终生成答案，可以去掉 `--no-llm`。

## 10. 规则修正过程

第一次跑评估时：

```text
entity_accuracy: 0.6
intent_accuracy: 0.8
graph_recall_at_k: 0.0
vector_recall_at_k: 0.95
```

发现问题：

- “我缺哪些技能”没有自动补全目标岗位 `RAG实习生`。
- “RAG项目应该怎么评估”意图被识别成项目建议，而不是评估方法。
- Neo4j 未启动时连接等待时间较长。

处理：

- 在 `job_skill_normalizer.py` 里加入候选人技能差距问题的默认目标岗位。
- 在 `job_rag_pipeline.py` 里调整意图识别优先级，让“评估”优先于“项目”。
- 在 `job_graph.py` 里先用 socket 检测 Neo4j 端口，避免长时间等待。

修正后：

```text
entity_accuracy: 1.0
intent_accuracy: 1.0
```

## 11. 旧医疗内容清理

用户确认已经备份原项目后，执行了清理。

删除的旧文件和目录包括：

```text
webui.py
build_up_graph.py
ner_data.py
ner_model.py
model/
finetune_demo/
ner_result/
img/
data/ent_aug/
data/lora_data/
data/medical.json
data/medical_new_2.json
data/ner_data_aug.txt
data/nl2cyhper_data-Copy1.txt
data/processjson.py
data/rel_aug.txt
RAGQnASystem_reproduction_report.docx
RUNBOOK_运行启动关闭说明.md
大模型_-_RAG医疗问答技术分析.md
tmp_data/tag2idx.npy
```

保留的内容：

```text
job_* 模块
data/job_rag
config
evals
login.py
user_data_storage.py
启动/关闭/初始化脚本
README.md
JOB_RAG_RUNBOOK.md
```

同时重写了：

```text
README.md
requirements.txt
```

## 12. README 更新

用户要求把项目运行方式写进 README。

已重写：

```text
README.md
```

包含：

- 项目介绍
- 功能说明
- 目录说明
- 依赖安装
- 配置说明
- 启动 Neo4j / Milvus / Ollama
- 初始化数据
- 启动系统
- 关闭系统
- 再次启动
- 测试问题
- 评估命令
- 常见问题

遇到的问题：

- PowerShell `Get-Content README.md` 显示乱码。

原因：

- PowerShell 当前终端按本地代码页读无 BOM 的 UTF-8。
- 文件本身是正常 UTF-8。

验证：

```powershell
D:\anaconda3\envs\RAGQnASystem\python.exe -c "from pathlib import Path; print(Path('README.md').read_text(encoding='utf-8')[:300])"
```

结果显示中文正常。

## 13. 当前如何运行

### 13.1 第一次运行

进入目录：

```powershell
cd /d D:\yanjiusheng\LLM\RAGQnASystem\RAGQnASystem-main
```

安装依赖：

```powershell
D:\anaconda3\envs\RAGQnASystem\python.exe -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
```

初始化数据：

```text
初始化岗位RAG数据.bat
```

启动系统：

```text
启动系统.bat
```

访问：

```text
http://127.0.0.1:8501
```

默认账号：

```text
admin
admin123
```

### 13.2 再次启动

如果没有改 `data/job_rag` 数据：

```text
启动系统.bat
```

### 13.3 关闭系统

```text
关闭系统.bat
```

## 14. 当前验证结果

### 14.1 语法检查

执行过：

```powershell
D:\anaconda3\envs\RAGQnASystem\python.exe -m py_compile job_config.py job_skill_normalizer.py job_graph.py job_vector.py job_rag_pipeline.py job_webui.py login.py user_data_storage.py build_job_graph.py build_milvus_index.py reset_job_graph.py evals\run_job_evals.py
```

结果：

```text
通过
```

### 14.2 页面检查

执行过：

```powershell
Invoke-WebRequest -UseBasicParsing http://127.0.0.1:8501
```

结果：

```text
StatusCode: 200
```

### 14.3 评估检查

执行过：

```powershell
D:\anaconda3\envs\RAGQnASystem\python.exe evals\run_job_evals.py --no-llm
```

结果：

```text
Entity Accuracy = 1.0
Intent Accuracy = 1.0
Graph Recall@K = 0.65
Vector Recall@K = 1.0
Answer Keyword Hit Rate = 1.0
Average Latency = 约 4553 ms
```

## 15. 当前项目还可以继续改进的地方

### 15.1 继续对比 embedding 模型

当前已经从 `HashingEmbedder` 升级到 `BAAI/bge-small-zh-v1.5`。

后续可以继续对比：

```text
bge-m3
m3e-base
text2vec-base-chinese
```

预期收益：

- 判断是否需要更强的 embedding 模型。
- 对比不同 embedding 的 Vector Recall@K 和响应延迟。

### 15.2 增加真实岗位数据

当前 `vector_docs.jsonl` 是小型种子数据。

后续可以加入：

- Boss 直聘 / 实习僧 / 牛客岗位 JD
- 自己的简历项目描述
- RAG / Agent 面试题
- 学习笔记

### 15.3 增加长期记忆

当前聊天记录主要是 Streamlit 会话内保存。

后续可以加入：

- SQLite 保存聊天历史
- Neo4j 保存用户画像
- Milvus 保存长期偏好和历史问答片段

### 15.4 增加更严格评估

当前评估是小测试集。

后续可以扩展：

- 20 到 50 条问题
- 人工评分
- 证据准确性评分
- RAGAS
- 多模型对比

### 15.5 项目展示优化

后续可以补：

- 架构图
- 效果截图
- GitHub README badge
- 项目亮点总结
- 简历项目描述模板

## 16. 总结

本次改造完成了从原始医疗知识图谱问答系统到岗位匹配混合 RAG 系统的切换。

最终项目具备：

- 岗位领域数据
- Neo4j 知识图谱
- Milvus 向量检索
- LangGraph 状态图
- Streamlit 页面
- 答案证据引用
- 评估模块
- 工程化配置
- 启动/关闭/初始化脚本
- README 运行说明
- 旧医疗内容清理

当前系统已经可以作为一个完整的“实习岗位匹配知识图谱 RAG”项目继续迭代。
