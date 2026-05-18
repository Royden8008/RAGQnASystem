# 大模型 - RAG医疗问答技术分析

> 导出自 ChatGPT，时间：2026/5/14 10:41:28

# 消息 1

## 用户

https://github.com/honeyandme/RAGQnASystem这个项目用到了哪些东西？为什么要用这些东西？项目是怎么用的这些东西？详细梳理一遍。

## 助手

下面我按你要的三个问题来梳理：

```text
1. 这个项目用到了哪些东西？
2. 为什么要用这些东西？
3. 项目是怎么用这些东西的？
```

先给你一句总览：

> 这个项目是一个**医疗知识图谱 RAG 问答系统**。它用 DiseaseKG 数据构建 Neo4j 医疗知识图谱，用 BERT/RoBERTa 做医学实体识别，用大模型做意图识别和最终回答生成，用 Streamlit 做网页界面。项目 README 明确写到，它利用 DiseaseKG 数据集与 Neo4j 构建知识图谱，结合 BERT 命名实体识别和 34B 大模型意图识别，实现医疗问答。

---

# 一、这个项目整体在干什么？

它的目标是做一个医疗问答机器人。

比如用户问：

```text
感冒了应该吃什么药？
```

系统大概会这样处理：

```text
用户问题：感冒了应该吃什么药？
  ↓
NER 实体识别：感冒
  ↓
大模型意图识别：查询疾病简介、查询疾病所需药品、查询疾病的治疗方法
  ↓
Neo4j 查询：
    感冒 → 疾病使用药品 → ?
    感冒 → 治疗的方法 → ?
    感冒 → 疾病简介 → ?
  ↓
把查到的知识拼成 Prompt
  ↓
大模型基于 Prompt 生成回答
  ↓
Streamlit 页面展示答案
```

所以这个项目的核心流程是：

```text
用户问题
  ↓
实体识别
  ↓
意图识别
  ↓
知识图谱查询
  ↓
Prompt 构造
  ↓
大模型生成回答
  ↓
网页展示
```

README 里也写到，这个项目采用知识图谱实现 RAG，并且区别于传统向量数据库 RAG，它使用知识图谱为大模型提供更精确的外部信息。

---

# 二、它用到的技术总表

| 模块 | 用到的东西 | 作用 |
|---|---|---|
| 编程语言 | Python | 主体开发语言 |
| 数据集 | DiseaseKG / `medical_new_2.json` | 提供疾病、症状、药品等原始医疗知识 |
| 图数据库 | Neo4j | 存储医疗知识图谱 |
| 图数据库连接 | py2neo | Python 连接和操作 Neo4j |
| 知识图谱构建 | 实体、关系、属性抽取 | 把 JSON 数据变成图结构 |
| 实体识别 | BERT / Chinese-RoBERTa + BiLSTM | 从问题里识别疾病、症状、药品等实体 |
| 规则识别 | Aho-Corasick 自动机 | 用实体词典快速匹配医学实体 |
| 实体对齐 | TF-IDF + 余弦相似度 | 把识别出的实体对齐到图谱标准实体名 |
| 意图识别 | Prompt Engineering + Ollama 大模型 | 判断用户想查什么 |
| 大模型生成 | Qwen 1.5 / Llama2-Chinese via Ollama | 根据知识图谱结果生成回答 |
| 前端界面 | Streamlit | 做网页问答界面 |
| 用户系统 | JSON 文件存储用户信息 | 实现登录、注册、管理员身份 |
| 深度学习框架 | PyTorch | 训练和加载 NER 模型 |
| NLP 工具 | Transformers | 加载 BERT/RoBERTa 模型 |
| 评估工具 | seqeval | 评估 NER 的 F1 分数 |
| 数据处理 | pandas、numpy、tqdm 等 | 数据读取、处理、进度显示 |

项目依赖文件里列出了 `torch`、`transformers`、`streamlit`、`py2neo`、`ollama`、`scikit_learn`、`seqeval`、`pyahocorasick`、`pandas`、`numpy`、`zhipuai`、`peft` 等库。

---

# 三、核心技术 1：DiseaseKG 医疗数据集

## 1. 它是什么？

这个项目使用的是医疗领域数据，README 里说数据来源于 Open-KG，并参考了 RAGOnMedicalKG、QASystemOnMedicalKG。

项目里的核心数据文件是：

```text
data/medical_new_2.json
```

里面包含大量医疗知识，例如：

```text
疾病名称
疾病简介
疾病病因
预防措施
治疗周期
治愈概率
易感人群
常用药品
推荐药品
宜吃食物
忌吃食物
检查项目
症状
治疗方法
并发疾病
药品生产商
```

## 2. 为什么要用它？

因为要做医疗问答，大模型本身可能会胡说。
所以需要一个外部医疗知识库，让模型回答时有依据。

比如用户问：

```text
急性肺脓肿需要做什么检查？
```

如果直接让大模型回答，它可能编造。
如果先查知识图谱，系统可以从图谱里查：

```text
急性肺脓肿 → 疾病所需检查 → ?
```

这样回答更可控。

## 3. 项目怎么用它？

项目用 `build_up_graph.py` 读取 `medical_new_2.json`，然后抽取实体和关系。

README 里说明，运行：

```bash
python build_up_graph.py --website  --user neo4j --password YourPassWord --dbname neo4j
```

就会根据 `data/medical_new_2.json` 创建知识图谱，并且自动在 `data` 文件夹下生成 `ent_aug` 文件夹和 `rel_aug.txt` 文件。

---

# 四、核心技术 2：Neo4j 知识图谱

## 1. 它是什么？

Neo4j 是图数据库，用来存：

```text
节点
关系
属性
```

在这个项目里，节点就是：

```text
疾病
药品
食物
检查项目
科目
疾病症状
治疗方法
药品商
```

README 里列出了 8 类实体，总规模约 4.4 万实体。

具体包括：

| 实体类型 | 中文含义 | 例子 |
|---|---|---|
| Disease | 疾病 | 急性肺脓肿 |
| Drug | 药品 | 布林佐胺滴眼液 |
| Food | 食物 | 芝麻 |
| Check | 检查项目 | 胸部 CT 检查 |
| Department | 科目 | 内科 |
| Producer | 在售药品 / 药品商相关 | 青阳醋酸地塞米松片 |
| Symptom | 疾病症状 | 乏力 |
| Cure | 治疗方法 | 抗生素药物治疗 |

## 2. 为什么要用 Neo4j？

因为医疗知识天然适合表示成图。

例如：

```text
感冒 → 疾病的症状 → 咳嗽
感冒 → 疾病的症状 → 发烧
感冒 → 疾病使用药品 → 感冒灵颗粒
感冒 → 疾病所属科目 → 呼吸内科
感冒 → 疾病忌吃食物 → 辛辣食物
```

这种“实体—关系—实体”的结构，用图数据库比普通文本更清楚。

如果用普通文档 RAG，需要从文本里找相似片段。
图谱 RAG 可以直接查：

```text
某个疾病的症状是什么？
某个疾病需要吃什么药？
某个疾病要做什么检查？
某个药品是谁生产的？
```

项目 README 里提到，它采用知识图谱为大模型提供更加精确的外部信息。

## 3. 项目怎么用 Neo4j？

`build_up_graph.py` 里做三件事：

### 第一步：创建节点

普通实体创建成节点：

```text
(:药品 {名称: "xxx"})
(:食物 {名称: "xxx"})
(:检查项目 {名称: "xxx"})
(:疾病症状 {名称: "xxx"})
```

疾病实体比较特殊，它有属性：

```text
(:疾病 {
  名称: xxx,
  疾病简介: xxx,
  疾病病因: xxx,
  预防措施: xxx,
  治疗周期: xxx,
  治愈概率: xxx,
  疾病易感人群: xxx
})
```

源码里 `import_disease_data` 使用 `py2neo.Node` 创建疾病节点，并把疾病简介、病因、预防措施、治疗周期、治愈概率、易感人群作为属性写进去。

### 第二步：创建关系

项目从 JSON 中抽取关系，例如：

```text
疾病 → 疾病使用药品 → 药品
疾病 → 疾病宜吃食物 → 食物
疾病 → 疾病忌吃食物 → 食物
疾病 → 疾病所需检查 → 检查项目
疾病 → 疾病所属科目 → 科目
疾病 → 疾病的症状 → 疾病症状
疾病 → 治疗的方法 → 治疗方法
疾病 → 疾病并发疾病 → 疾病
药品商 → 生产 → 药品
```

README 中列出了 11 类关系，总规模约 31 万关系。

### 第三步：保存实体和关系文件

项目还会生成：

```text
data/ent_aug/疾病.txt
data/ent_aug/药品.txt
data/ent_aug/食物.txt
data/ent_aug/检查项目.txt
data/ent_aug/科目.txt
data/ent_aug/疾病症状.txt
data/ent_aug/治疗方法.txt
data/ent_aug/药品商.txt

data/rel_aug.txt
```

这些文件后面会用于实体识别、规则匹配和实体对齐。

---

# 五、核心技术 3：py2neo

## 1. 它是什么？

`py2neo` 是 Python 操作 Neo4j 的库。

项目依赖里有：

```text
py2neo==2021.2.4
```

## 2. 为什么要用它？

因为项目主体是 Python，而 Neo4j 是数据库。
Python 需要一个连接 Neo4j 的工具。

## 3. 项目怎么用它？

在 `build_up_graph.py` 里，它用 py2neo 连接 Neo4j：

```python
client = py2neo.Graph(
    args.website,
    user=args.user,
    password=args.password,
    name=args.dbname
)
```

然后用：

```python
client.create(node)
client.run(cypher)
```

完成建图和查询。源码中 `create_all_relationship` 会拼接 Cypher 语句创建关系。

在 `webui.py` 里，它也用 py2neo 连接 Neo4j：

```python
client = py2neo.Graph(
    '
    user='neo4j',
    password='...',
    name='neo4j'
)
```

然后根据实体和意图查询知识图谱。

这里要注意：源码里有硬编码的 Neo4j 密码，你复现时需要改成你自己的密码。

---

# 六、核心技术 4：NER 实体识别

## 1. 它是什么？

NER，全称是 Named Entity Recognition，中文叫命名实体识别。

在这个项目里，它负责从用户问题中识别医学实体。

例如：

```text
输入：感冒了应该吃什么药？
输出：疾病 = 感冒
```

再比如：

```text
输入：布洛芬是谁生产的？
输出：药品 = 布洛芬
```

README 中说明，项目用 `ner_data.py` 根据 `medical_new_2.json` 创建 NER 数据集，并采用 BIO 标注策略。

BIO 标注大概是：

```text
感 B-疾病
冒 I-疾病
了 O
应 O
该 O
吃 O
什 O
么 O
药 O
```

## 2. 为什么要用 NER？

因为用户问的是自然语言，Neo4j 查询需要准确实体名。

用户说：

```text
我感冒了怎么办？
```

系统要知道“感冒”是图谱里的疾病实体。

如果识别不到实体，后面就无法查：

```text
感冒 → 疾病使用药品 → ?
感冒 → 治疗的方法 → ?
感冒 → 疾病的症状 → ?
```

所以 NER 是知识图谱 RAG 的入口。

## 3. 项目怎么用 NER？

项目里有两个层次：

```text
规则识别
BERT/RoBERTa 模型识别
```

### 方式一：规则识别

`ner_model.py` 中有 `rule_find` 类。它读取 `data/ent_aug` 里的实体词典，然后用 Aho-Corasick 自动机做快速匹配。源码中导入了 `ahocorasick`，并为不同实体类型构建自动机。

比如实体词典里有：

```text
感冒
肺炎
糖尿病
布洛芬
胸部CT检查
```

用户输入：

```text
糖尿病需要做什么检查？
```

规则匹配可以直接找到：

```text
糖尿病 → 疾病
```

### 方式二：BERT/RoBERTa 识别

README 中给出了 NER 模型结构：使用 `BertModel.from_pretrained` 加载 BERT/RoBERTa，然后接 LSTM，再接 Linear 分类层，最后输出 BIO 标签。

结构可以理解成：

```text
输入句子
  ↓
BERT / RoBERTa 编码
  ↓
BiLSTM 捕捉上下文序列信息
  ↓
Linear 分类
  ↓
每个字对应一个 BIO 标签
  ↓
得到实体
```

项目加载的模型路径是：

```text
model/chinese-roberta-wwm-ext
```

`webui.py` 中会加载：

```python
bert_tokenizer = BertTokenizer.from_pretrained(model_name)
bert_model = zwk.Bert_Model(...)
bert_model.load_state_dict(torch.load(...))
```

---

# 七、核心技术 5：Chinese-RoBERTa / BERT

## 1. 它是什么？

BERT / RoBERTa 是中文文本理解模型。
项目使用它来做医学实体识别。

README 里说，如果需要重新训练，需要下载 `chinese-roberta-wwm-ext`，并保存在 `model` 文件夹下。

## 2. 为什么要用它？

因为医学实体识别不能只靠简单关键词。

例如：

```text
我最近老是胸闷气短，是不是有什么问题？
```

这里可能涉及：

```text
胸闷
气短
```

这些是症状实体。

规则匹配能解决一部分问题，但模型可以利用上下文，更适合处理复杂表达。

## 3. 项目怎么用它？

项目定义了：

```python
class Bert_Model(nn.Module):
    ...
```

结构是：

```text
BERT / RoBERTa
  ↓
LSTM
  ↓
Linear
  ↓
CrossEntropyLoss
```

训练完成后，保存模型权重：

```text
model/best_roberta_rnn_model_ent_aug.pt
```

Web 运行时加载这个权重进行推理。

README 还说明，项目使用实体替换、实体掩码、实体拼接三种数据增强策略，使 RoBERTa 的 F1 从 96.77% 提升到 97.40%。

---

# 八、核心技术 6：Aho-Corasick 自动机

## 1. 它是什么？

Aho-Corasick 是一种多模式字符串匹配算法。

你可以简单理解成：

```text
给它一堆实体词典，它可以很快从一句话里找出出现过的实体。
```

比如词典：

```text
感冒
肺炎
糖尿病
布洛芬
阿莫西林
```

用户输入：

```text
感冒可以吃阿莫西林吗？
```

它可以快速匹配：

```text
感冒
阿莫西林
```

## 2. 为什么要用它？

原因有两个：

第一，医学实体词典已经存在。
项目构建知识图谱时已经生成了大量实体文件：

```text
疾病.txt
药品.txt
症状.txt
检查项目.txt
```

第二，规则匹配速度快、可控。
如果用户直接说出了图谱中的标准实体名，规则匹配很稳。

## 3. 项目怎么用它？

`ner_model.py` 里的 `rule_find` 会读取：

```text
data/ent_aug/食物.txt
data/ent_aug/药品商.txt
data/ent_aug/治疗方法.txt
data/ent_aug/药品.txt
data/ent_aug/检查项目.txt
data/ent_aug/疾病.txt
data/ent_aug/疾病症状.txt
data/ent_aug/科目.txt
```

然后分别构建自动机。源码中可以看到 `self.ahos = [ahocorasick.Automaton() ...]`，并对每类实体调用 `add_word` 和 `make_automaton`。

---

# 九、核心技术 7：TF-IDF 实体对齐

## 1. 它是什么？

TF-IDF 实体对齐是把识别出来的实体，匹配到知识图谱中的标准实体名。

比如用户说：

```text
肚子痛
```

图谱里可能叫：

```text
腹痛
```

或者用户输入：

```text
胸部ct
```

图谱里叫：

```text
胸部CT检查
```

系统需要把非标准说法对齐到标准实体。

## 2. 为什么要用它？

因为知识图谱查询要求实体名准确。

Neo4j 里可能有：

```text
(:疾病 {名称: "急性肺脓肿"})
```

如果用户输入实体名不一致，查询可能查不到。

所以需要实体对齐。

## 3. 项目怎么用它？

`ner_model.py` 中有 `tfidf_alignment` 类，使用：

```python
TfidfVectorizer(analyzer="char")
cosine_similarity
```

依赖里也有 `scikit_learn`。

它的基本逻辑是：

```text
读取图谱实体词典
  ↓
用字符级 TF-IDF 表示每个标准实体
  ↓
把识别出来的实体也转成 TF-IDF 向量
  ↓
计算余弦相似度
  ↓
相似度超过阈值，就对齐到最相似的图谱实体
```

源码里设置了一个阈值：

```text
max_score >= 0.5
```

满足条件才会接受对齐结果。

---

# 十、核心技术 8：意图识别

## 1. 它是什么？

意图识别就是判断用户到底想查什么。

例如：

```text
感冒了怎么办？
```

可能包含多个意图：

```text
查询疾病简介
查询疾病所需药品
查询疾病的治疗方法
查询疾病所需检查项目
查询疾病宜吃食物
```

README 里说，项目把意图分为 16 类，并通过 Prompt 工程让大模型做意图识别。

## 2. 为什么要用意图识别？

因为同一个实体可以查很多关系。

以“感冒”为例：

```text
感冒 → 疾病简介 → ?
感冒 → 疾病病因 → ?
感冒 → 预防措施 → ?
感冒 → 疾病使用药品 → ?
感冒 → 疾病宜吃食物 → ?
感冒 → 疾病忌吃食物 → ?
感冒 → 疾病所需检查 → ?
感冒 → 疾病所属科目 → ?
感冒 → 疾病的症状 → ?
感冒 → 治疗的方法 → ?
感冒 → 疾病并发疾病 → ?
```

用户问：

```text
感冒有什么症状？
```

系统应该查：

```text
感冒 → 疾病的症状 → ?
```

用户问：

```text
感冒不能吃什么？
```

系统应该查：

```text
感冒 → 疾病忌吃食物 → ?
```

所以意图识别决定后面查哪条关系。

## 3. 项目怎么用它？

`webui.py` 中有 `Intent_Recognition(query, choice)` 函数。它构造了一个很长的 Prompt，让大模型从预定义意图中选择。

项目预定义的意图包括：

```text
查询疾病简介
查询疾病病因
查询疾病预防措施
查询疾病治疗周期
查询治愈概率
查询疾病易感人群
查询疾病所需药品
查询疾病宜吃食物
查询疾病忌吃食物
查询疾病所需检查项目
查询疾病所属科目
查询疾病的症状
查询疾病的治疗方法
查询疾病的并发疾病
查询药品的生产商
```

README 中也说明，它综合比较了规则匹配、训练模型、提示工程三种策略，最终采用提示工程，因为这种方式可以减少人工标注成本，并支持多意图识别。

---

# 十一、核心技术 9：Ollama + Qwen / Llama2-Chinese

## 1. 它是什么？

Ollama 是本地运行大模型的工具。
这个项目通过 Python 的 `ollama` 包调用本地模型。

依赖里有：

```text
ollama==0.2.0
```

项目界面里可以选择：

```text
Qwen 1.5
Llama2-Chinese
```

`webui.py` 中映射为：

```python
choice = 'qwen:32b'
# 或
choice = 'llama2-chinese:13b-chat-q8_0'
```

## 2. 为什么要用大模型？

这个项目里大模型做两件事：

```text
1. 意图识别
2. 根据知识图谱查询结果生成最终回答
```

医疗问答不能只返回图谱查询结果。

图谱查出来可能是：

```text
感冒的药品：感冒灵颗粒、布洛芬、对乙酰氨基酚
感冒的治疗方法：休息、多饮水、对症治疗
```

用户需要的是自然语言回答：

```text
根据知识库信息，感冒治疗通常以对症治疗为主，可以注意休息、多饮水。药品方面可能涉及感冒灵颗粒、布洛芬、对乙酰氨基酚等。具体用药建议遵医嘱。
```

这个“组织语言”的工作适合大模型。

## 3. 项目怎么用它？

项目有两处调用 Ollama。

### 第一处：意图识别

```python
ollama.generate(model=choice, prompt=prompt)
```

它让大模型输出意图类别。

### 第二处：最终回答生成

```python
ollama.chat(
    model=choice,
    messages=[{'role': 'user', 'content': prompt}],
    stream=True
)
```

它把知识图谱查询结果拼进 Prompt，然后让大模型生成回答，并且使用流式输出。

---

# 十二、核心技术 10：Prompt Engineering

## 1. 它是什么？

Prompt Engineering 就是设计提示词，让大模型按要求完成任务。

项目里 Prompt 分两类：

```text
意图识别 Prompt
回答生成 Prompt
```

## 2. 为什么要用 Prompt？

因为项目没有训练一个专门的意图分类模型。
它选择让大模型根据提示词完成分类。

README 里说，项目结合上下文学习和思维链技术，使用大模型对用户提问进行意图识别，以减少人工标注成本。

## 3. 项目怎么用？

### 意图识别 Prompt

`Intent_Recognition` 里明确告诉大模型：

```text
你只能从 16 个类别里选择
输出类别数量不要超过 5 个
如果用户问疾病问题，一般要包含查询疾病简介
给出简短解释
```

并提供示例：

```text
输入：感冒了，怎么办才好？
输出：["查询疾病简介","查询疾病所需药品", "查询疾病的治疗方法"]
```

### 回答生成 Prompt

`generate_prompt` 里构造了一个严格的回答指令：

```text
你是一个医疗问答机器人
必须完全基于给定提示回答
不可自由发挥
如果根据提示无法回答，就回答“根据已知信息无法回答该问题”
如果问题不是医疗相关的，回答“我只能回答医疗相关的问题。”
```

这个设计的目的是减少大模型乱编。

---

# 十三、核心技术 11：知识图谱查询模板

## 1. 它是什么？

这个项目没有让大模型自由生成 Cypher。
它采用“意图 → 固定查询模板”的方式。

README 里写到，项目为每一个意图设置了一个查询语句。

## 2. 为什么要这样做？

因为让大模型直接生成 Cypher 有风险：

```text
可能语法错
可能关系名错
可能查错节点
可能有安全风险
```

固定模板更稳。

比如识别到：

```text
实体：感冒
意图：查询疾病的症状
```

就用固定查询：

```cypher
MATCH (a:疾病 {名称: '感冒'})-[r:疾病的症状]->(b:疾病症状)
RETURN b.名称
```

## 3. 项目怎么用？

`webui.py` 中有两个重要函数：

```python
add_shuxing_prompt(entity, shuxing, client)
add_lianxi_prompt(entity, lianxi, target, client)
```

### 查询属性

比如查询疾病简介：

```cypher
match (a:疾病{名称:'感冒'}) return a.疾病简介
```

对应：

```python
add_shuxing_prompt(entity, '疾病简介', client)
```

### 查询关系

比如查询疾病症状：

```cypher
match (a:疾病{名称:'感冒'})-[r:疾病的症状]->(b:疾病症状)
return b.名称
```

对应：

```python
add_lianxi_prompt(entity, '疾病的症状', '疾病症状', client)
```

`generate_prompt` 会根据大模型意图识别结果，决定调用哪些查询函数。

---

# 十四、核心技术 12：Streamlit 前端

## 1. 它是什么？

Streamlit 是一个 Python Web 应用框架，可以快速做网页界面。

依赖里有：

```text
streamlit==1.32.2
```

README 里说，项目用 Streamlit 部署界面，支持注册登录、大模型选择、多窗口对话等功能。

## 2. 为什么要用 Streamlit？

因为它适合快速做 AI Demo。

如果用传统前后端，你可能要写：

```text
Vue / React
FastAPI / Flask
接口
页面
状态管理
```

Streamlit 可以直接用 Python 写界面：

```python
st.title()
st.sidebar()
st.chat_input()
st.chat_message()
st.selectbox()
st.button()
```

对学生项目和算法 Demo 很友好。

## 3. 项目怎么用它？

启动命令是：

```bash
streamlit run login.py
```

README 中明确给出了这个启动方式。

界面功能包括：

```text
登录
注册
管理员 / 普通用户身份
选择大模型
新建多个对话窗口
输入医疗问题
显示回答
管理员查看实体识别结果
管理员查看意图识别结果
管理员查看知识库查询信息
跳转 Neo4j 修改知识图谱
```

`webui.py` 中用 `st.session_state` 保存多轮对话窗口和历史消息。

---

# 十五、核心技术 13：登录 / 注册 / 用户数据存储

## 1. 它是什么？

项目有一个简单用户系统。

主要文件：

```text
login.py
user_data_storage.py
```

## 2. 为什么要用它？

它让系统看起来更像完整应用，而不是一个简单脚本。

项目区分：

```text
普通用户
管理员
```

普通用户可以问答。
管理员可以查看更多调试信息，例如：

```text
实体识别结果
意图识别结果
知识库查询信息
```

## 3. 项目怎么用？

`user_data_storage.py` 中定义了 `Credentials` 类，用 JSON 文件保存用户信息。源码里默认初始化一个管理员账号：

```text
用户名：admin
密码：admin123
is_admin=True
```

并把用户数据存到：

```text
tmp_data/user_credentials.json
```

这个做法适合 Demo，但不适合真实生产系统。真实系统需要密码加密、权限控制和数据库存储。

---

# 十六、核心技术 14：PyTorch

## 1. 它是什么？

PyTorch 是深度学习框架。

依赖里有：

```text
torch==2.2.1+cu118
```

## 2. 为什么要用它？

项目需要训练和运行 NER 模型。

BERT/RoBERTa + LSTM + Linear 这些模型结构都需要 PyTorch 支持。

## 3. 项目怎么用？

`ner_model.py` 中：

```python
from torch import nn
from torch.utils.data import Dataset, DataLoader
```

它定义数据集、模型、损失函数、训练流程和评估流程。

Web 运行时，`webui.py` 会判断有没有 GPU：

```python
device = torch.device('cuda') if torch.cuda.is_available() else torch.device('cpu')
```

然后把 NER 模型加载到对应设备上。

---

# 十七、核心技术 15：Transformers

## 1. 它是什么？

Transformers 是 Hugging Face 的模型库。

依赖里有：

```text
transformers==4.39.0
```

## 2. 为什么要用它？

因为项目要加载 BERT / RoBERTa。

## 3. 项目怎么用？

`ner_model.py` 中：

```python
from transformers import BertModel, BertTokenizer
```

`webui.py` 中：

```python
bert_tokenizer = BertTokenizer.from_pretrained(model_name)
```

作用是：

```text
Tokenizer：把中文句子变成 token id
BertModel：把 token id 编码成上下文向量
```

---

# 十八、核心技术 16：seqeval

## 1. 它是什么？

`seqeval` 是序列标注任务常用评估库。

依赖里有：

```text
seqeval==1.2.2
```

## 2. 为什么要用它？

NER 是序列标注任务，需要评估实体识别效果。

常用指标是：

```text
Precision
Recall
F1 Score
```

README 中展示了 BERT 和 RoBERTa 在是否使用数据增强下的 F1 分数。

## 3. 项目怎么用？

`ner_model.py` 中导入：

```python
from seqeval.metrics import f1_score
```

用于评估 NER 模型输出标签和真实标签之间的 F1。

---

# 十九、核心技术 17：数据增强

## 1. 它是什么？

项目对 NER 数据做了三种增强：

```text
实体替换
实体掩码
实体拼接
```

README 中明确写到，使用这三种数据增强策略提升了 RoBERTa 模型性能。

## 2. 为什么要用？

因为医学 NER 数据标注成本高。
数据增强可以制造更多训练样本，提升模型泛化能力。

比如原句：

```text
感冒应该吃什么药？
```

实体替换后：

```text
肺炎应该吃什么药？
```

实体掩码后：

```text
感□应该吃什么药？
```

实体拼接后：

```text
感冒肺炎应该吃什么药？
```

这些可以让模型更适应不同表达。

## 3. 项目怎么用？

`ner_model.py` 中有 `Entity_Extend` 类，实现实体替换、实体掩码、实体拼接。源码中可以看到 `entity_replace`、`entity_mask` 等函数。

---

# 二十、完整运行时流程

现在把整个项目串起来。

## 阶段一：构建知识图谱

运行：

```bash
python build_up_graph.py --website  --user neo4j --password YourPassWord --dbname neo4j
```

发生的事情：

```text
读取 data/medical_new_2.json
  ↓
抽取疾病、药品、食物、检查项目、科目、症状、治疗方法、药品商
  ↓
抽取关系：
    疾病使用药品
    疾病宜吃食物
    疾病忌吃食物
    疾病所需检查
    疾病所属科目
    疾病的症状
    治疗的方法
    疾病并发疾病
    药品商生产药品
  ↓
保存实体文件 data/ent_aug/*.txt
  ↓
保存关系文件 data/rel_aug.txt
  ↓
导入 Neo4j
```

---

## 阶段二：训练或加载 NER 模型

可以运行：

```bash
python ner_data.py
python ner_model.py
```

README 里说明，如果不想训练，可以下载训练好的模型放到 `model` 文件夹下。

发生的事情：

```text
根据医疗文本和实体词典生成 BIO 标注数据
  ↓
用 BERT/RoBERTa + LSTM 训练序列标注模型
  ↓
用 seqeval 评估 F1
  ↓
保存模型权重
```

---

## 阶段三：启动 Web 系统

运行：

```bash
streamlit run login.py
```

发生的事情：

```text
打开登录页面
  ↓
用户登录或注册
  ↓
进入医疗问答界面
  ↓
选择 Qwen 1.5 或 Llama2-Chinese
  ↓
输入问题
```

---

## 阶段四：用户提问后的处理流程

以这个问题为例：

```text
糖尿病需要做什么检查？
```

系统处理：

### 1. 实体识别

```text
识别出：糖尿病
类型：疾病
```

### 2. 意图识别

大模型判断：

```text
查询疾病简介
查询疾病所需检查项目
```

### 3. 查询 Neo4j

根据意图执行：

```cypher
MATCH (a:疾病 {名称:'糖尿病'})-[r:疾病所需检查]->(b:检查项目)
RETURN b.名称
```

同时可能查：

```cypher
MATCH (a:疾病 {名称:'糖尿病'})
RETURN a.疾病简介
```

### 4. 构造 Prompt

把查到的内容拼进去：

```text
<指令>
你是一个医疗问答机器人，你需要根据给定的提示回答用户的问题。

<提示>
用户对糖尿病可能有查询疾病所需检查需求，知识库内容如下：
血糖检查、糖化血红蛋白检查、尿糖检查...

<用户问题>
糖尿病需要做什么检查？

<注意>
你的回答必须完全基于提示内容。
```

### 5. 大模型生成答案

大模型根据提示生成：

```text
根据知识库信息，糖尿病相关检查包括血糖检查、糖化血红蛋白检查、尿糖检查等。具体检查项目应结合医生诊断确定。
```

### 6. 页面展示

Streamlit 显示回答。
如果是管理员，还能展开查看：

```text
实体识别结果
意图识别结果
知识库查询信息
```

---

# 二十一、这个项目和普通向量 RAG 的区别

普通向量 RAG：

```text
文档 → 切分 chunk → Embedding → 向量数据库 → 相似度检索 → LLM
```

这个项目：

```text
医疗 JSON 数据 → 实体关系抽取 → Neo4j 知识图谱
用户问题 → 实体识别 → 意图识别 → Cypher 查询 → LLM
```

所以它的重点是：

```text
知识图谱
实体识别
意图识别
图查询
Prompt 约束回答
```

README 也明确说，本项目采用知识图谱实现 RAG，传统 RAG 通常使用向量数据库。

---

# 二十二、你复现这个项目时真正要会什么？

按重要程度排：

## 第一层：必须会

```text
Python 基础
Conda / pip 环境配置
Streamlit 启动
Neo4j 安装和启动
Ollama 安装和模型运行
```

## 第二层：需要理解

```text
知识图谱是什么
实体、关系、属性是什么
Cypher 查询是什么
NER 是什么
Prompt 意图识别是什么
```

## 第三层：进阶理解

```text
BERT/RoBERTa
BIO 标注
LSTM 序列标注
TF-IDF 实体对齐
Aho-Corasick 规则匹配
多意图识别
```

---

# 二十三、你可以这样记这个项目

这个项目可以拆成 5 个核心模块：

```text
1. 数据建图模块
   medical_new_2.json → Neo4j

2. 实体识别模块
   用户问题 → 疾病 / 药品 / 症状等实体

3. 意图识别模块
   用户问题 → 想查简介、病因、药品、检查、症状等

4. 图谱检索模块
   实体 + 意图 → Cypher 查询 → 图谱结果

5. 生成与展示模块
   图谱结果 + 用户问题 → Prompt → 大模型回答 → Streamlit 展示
```

一句话总结：

> 这个项目用 **Neo4j 存医疗知识图谱**，用 **BERT/RoBERTa 识别用户问题中的医学实体**，用 **Ollama 大模型识别用户意图并生成答案**，用 **py2neo 查询图谱**，最后用 **Streamlit 做成可交互的医疗问答网页**。它这么设计的原因是：医疗问答需要较可靠的外部知识，知识图谱可以提供结构化、可查询的医学事实，大模型负责理解问题和组织语言。

