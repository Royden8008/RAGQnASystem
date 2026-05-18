# RAGQnASystem 运行、关闭、再次启动说明

本文档记录当前已复现好的本机运行方式，适用于路径：

```powershell
D:\yanjiusheng\LLM\RAGQnASystem\RAGQnASystem-main
```

当前复现版本使用：

- Python/Conda 环境：`RAGQnASystem`
- Neo4j：Docker 容器 `ragqna-neo4j`
- Ollama 模型：`deepseek-r1:7b`
- Web 页面：Streamlit，端口 `8501`
- Neo4j 页面：端口 `7474`
- Ollama API：端口 `11434`

## 1. 访问地址和账号

启动成功后访问：

```text
http://127.0.0.1:8501
```

管理员账号：

```text
用户名：admin
密码：admin123
```

Neo4j 浏览器地址：

```text
http://127.0.0.1:7474
```

Neo4j 登录信息：

```text
用户名：neo4j
密码：wei8kang7.long
```

## 2. 一键启动顺序

请按顺序执行：先启动 Neo4j，再启动 Ollama，最后启动 Streamlit。

### 2.1 打开 PowerShell

建议使用普通 PowerShell 即可。如果 Docker 命令没有权限，请打开 Docker Desktop 后再试。

进入项目目录：

```powershell
cd D:\yanjiusheng\LLM\RAGQnASystem\RAGQnASystem-main
```

### 2.2 启动 Neo4j

如果 Docker Desktop 没启动，先手动打开 Docker Desktop，等它显示 Engine running。

启动 Neo4j 容器：

```powershell
docker start ragqna-neo4j
或者直接去docker desktop点就行。
```

检查 Neo4j 容器是否运行：

```powershell
docker ps --filter "name=ragqna-neo4j"
```

检查 Neo4j 端口：

```powershell
Test-NetConnection 127.0.0.1 -Port 7474
```

如果 `TcpTestSucceeded` 是 `True`，说明 Neo4j HTTP 端口正常。

再检查 Bolt 端口：

```powershell
Test-NetConnection 127.0.0.1 -Port 7687
```

### 2.3 启动 Ollama

先检查 Ollama 是否已经运行：

```powershell
Get-Process ollama -ErrorAction SilentlyContinue
```

如果没有输出，启动 Ollama 服务：

```powershell
Start-Process -FilePath "E:\ollama\ollama.exe" -ArgumentList "serve" -WindowStyle Hidden
```

检查 Ollama 端口：

```powershell
Test-NetConnection 127.0.0.1 -Port 11434
```

检查本机模型列表：

```powershell
E:\ollama\ollama.exe list
```

当前项目配置使用：

```text
deepseek-r1:7b
```

如果列表里没有 `deepseek-r1:7b`，需要先拉取模型：

```powershell
E:\ollama\ollama.exe pull deepseek-r1:7b
```

### 2.4 启动 Streamlit 页面

在项目目录执行：

```powershell
cmd.exe /c start "RAGQnASystem Streamlit" /min "D:\anaconda3\envs\RAGQnASystem\Scripts\streamlit.exe" run login.py --server.address 127.0.0.1 --server.port 8501 --server.headless true --browser.gatherUsageStats false
```

说明：

- 会启动一个最小化的控制台窗口。
- 不要关闭这个窗口；关闭后页面服务也会停止。
- 使用 `--browser.gatherUsageStats false` 是为了跳过 Streamlit 首次运行的邮箱提示。
这个邮箱是Streamlit 第一次启动时的官方提示，意思是问要不要留下邮箱，用来接收 Streamlit 官方的新闻、教程、推广邮件。
你可以直接不填，按回车跳过。它和这个项目没有关系

检查 Streamlit 是否启动成功：

```powershell
Test-NetConnection 127.0.0.1 -Port 8501
```

如果 `TcpTestSucceeded` 是 `True`，再访问：

```text
http://127.0.0.1:8501
```

也可以用命令检查 HTTP 状态：

```powershell
(Invoke-WebRequest -UseBasicParsing http://127.0.0.1:8501).StatusCode
```

返回 `200` 表示页面可访问。

## 3. 完整状态检查

### 3.1 检查 Neo4j

```powershell
docker ps --filter "name=ragqna-neo4j" --format "{{.Names}} {{.Status}} {{.Ports}}"
```

检查图谱节点和关系数量：

```powershell
D:\anaconda3\envs\RAGQnASystem\python.exe -c "from py2neo import Graph; g=Graph('http://localhost:7474', user='neo4j', password='wei8kang7.long', name='neo4j'); print(g.run('MATCH (n) RETURN count(n) AS nodes').data()[0]); print(g.run('MATCH ()-[r]->() RETURN count(r) AS rels').data()[0])"
```

正常结果应接近：

```text
{'nodes': 49266}
{'rels': 302980}
```

### 3.2 检查 Ollama

```powershell
Get-Process ollama -ErrorAction SilentlyContinue
Test-NetConnection 127.0.0.1 -Port 11434
E:\ollama\ollama.exe list
```

### 3.3 检查 Streamlit

```powershell
Test-NetConnection 127.0.0.1 -Port 8501
Get-NetTCPConnection -LocalPort 8501 -ErrorAction SilentlyContinue
```

## 4. 正常关闭

建议按反向顺序关闭：先关 Streamlit，再关 Ollama，最后关 Neo4j。

### 4.1 关闭 Streamlit

方式一：直接关闭最小化的 `RAGQnASystem Streamlit` 控制台窗口。

方式二：用端口查到进程并停止，只停止占用 `8501` 的进程：

```powershell
$pids = Get-NetTCPConnection -LocalPort 8501 -ErrorAction SilentlyContinue | Select-Object -ExpandProperty OwningProcess -Unique
$pids | ForEach-Object { Stop-Process -Id $_ -Force }
```

验证是否关闭：

```powershell
Test-NetConnection 127.0.0.1 -Port 8501
```

如果 `TcpTestSucceeded` 是 `False`，说明 Streamlit 已关闭。

### 4.2 关闭 Ollama

如果当前只为本项目使用 Ollama，可以关闭：

```powershell
Stop-Process -Name ollama -Force -ErrorAction SilentlyContinue
```

验证：

```powershell
Test-NetConnection 127.0.0.1 -Port 11434
```

如果你还有其他程序正在使用 Ollama，可以不关闭 Ollama。

### 4.3 关闭 Neo4j

```powershell
docker stop ragqna-neo4j
```

验证：

```powershell
docker ps --filter "name=ragqna-neo4j"
Test-NetConnection 127.0.0.1 -Port 7474
```

如果容器不在 `docker ps` 结果里，且 `7474` 不通，说明 Neo4j 已关闭。

## 5. 再次启动

下次开机或关闭后再次启动，按下面三步即可。

### 5.1 启动 Docker Desktop

先打开 Docker Desktop，并等待 Docker Engine running。

### 5.2 启动 Neo4j

```powershell
docker start ragqna-neo4j
```

确认：

```powershell
Test-NetConnection 127.0.0.1 -Port 7474
```

### 5.3 启动 Ollama

```powershell
Start-Process -FilePath "E:\ollama\ollama.exe" -ArgumentList "serve" -WindowStyle Hidden
```

确认：

```powershell
Test-NetConnection 127.0.0.1 -Port 11434
E:\ollama\ollama.exe list
```

### 5.4 启动页面
```powershell
cd D:\yanjiusheng\LLM\RAGQnASystem\RAGQnASystem-main
cmd.exe /c start "RAGQnASystem Streamlit" /min "D:\anaconda3\envs\RAGQnASystem\Scripts\streamlit.exe" run login.py --server.address 127.0.0.1 --server.port 8501 --server.headless true --browser.gatherUsageStats false
```
访问：
```text
http://127.0.0.1:8501
```
## 6. 重启某一个服务

### 6.1 只重启 Streamlit

关闭：
```powershell
$pids = Get-NetTCPConnection -LocalPort 8501 -ErrorAction SilentlyContinue | Select-Object -ExpandProperty OwningProcess -Unique
$pids | ForEach-Object { Stop-Process -Id $_ -Force }
```

重新启动：

```powershell
cd D:\yanjiusheng\LLM\RAGQnASystem\RAGQnASystem-main
cmd.exe /c start "RAGQnASystem Streamlit" /min "D:\anaconda3\envs\RAGQnASystem\Scripts\streamlit.exe" run login.py --server.address 127.0.0.1 --server.port 8501 --server.headless true --browser.gatherUsageStats false
```

### 6.2 只重启 Neo4j

```powershell
docker restart ragqna-neo4j
```

### 6.3 只重启 Ollama

```powershell
Stop-Process -Name ollama -Force -ErrorAction SilentlyContinue
Start-Process -FilePath "E:\ollama\ollama.exe" -ArgumentList "serve" -WindowStyle Hidden
```

## 7. 常见问题

### 7.1 页面打不开

先检查：
```powershell
Test-NetConnection 127.0.0.1 -Port 8501
```
如果是 `False`，说明 Streamlit 没启动，重新执行启动页面命令。

### 7.2 登录后问答报 Neo4j 连接错误

检查 Neo4j：
```powershell
docker ps --filter "name=ragqna-neo4j"
Test-NetConnection 127.0.0.1 -Port 7474
```
如果容器没运行：
```powershell
docker start ragqna-neo4j
```
### 7.3 登录后模型回答报 Ollama 连接错误

检查 Ollama：
```powershell
Test-NetConnection 127.0.0.1 -Port 11434
E:\ollama\ollama.exe list
```
如果端口不通：
```powershell
Start-Process -FilePath "E:\ollama\ollama.exe" -ArgumentList "serve" -WindowStyle Hidden
```

### 7.4 页面启动时卡在 Streamlit 邮箱提示

启动命令必须带：
```powershell
--browser.gatherUsageStats false
```
推荐使用本文档里的完整启动命令。

### 7.5 NER 模型是否已经启用
当前已经具备：

```text
model\best_roberta_rnn_model_ent_aug.pt
model\chinese-roberta-wwm-ext\
```

可以验证：

```powershell
cd D:\yanjiusheng\LLM\RAGQnASystem\RAGQnASystem-main
D:\anaconda3\envs\RAGQnASystem\python.exe -c "import pickle, torch; from transformers import BertTokenizer; import ner_model as zwk; model_name=r'model/chinese-roberta-wwm-ext'; tok=BertTokenizer.from_pretrained(model_name); tag2idx=pickle.load(open(r'tmp_data/tag2idx.npy','rb')); m=zwk.Bert_Model(model_name, hidden_size=128, tag_num=len(tag2idx), bi=True); missing, unexpected=m.load_state_dict(torch.load(r'model/best_roberta_rnn_model_ent_aug.pt', map_location='cpu'), strict=False); print('missing', len(missing), 'unexpected', len(unexpected))"
```

正常应输出：

```text
missing 0 unexpected 0
```

## 8. 不建议随便执行的命令

不要随便执行：

```powershell
Stop-Process -Name python -Force
```

原因：这会关闭所有 Python 程序，可能误杀其他项目。关闭 Streamlit 时请优先按 `8501` 端口查 PID。

不要删除 Docker volume：

```powershell
docker volume rm ragqna_neo4j_data
```

原因：这会删除已经导入好的 Neo4j 图谱数据。

