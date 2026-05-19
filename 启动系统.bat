@echo off
cd /d D:\yanjiusheng\LLM\RAGQnASystem\RAGQnASystem-main
echo [1/4] Starting Neo4j Docker container...
docker start ragqna-neo4j

echo [2/4] Starting Milvus Docker containers...
docker start milvus-etcd milvus-minio milvus-standalone

echo [3/4] Starting Ollama service...
start "" /min "E:\ollama\ollama.exe" serve

echo [4/4] Starting Streamlit page...
D:\anaconda3\envs\RAGQnASystem\Scripts\streamlit.exe run login.py
pause
