@echo off
cd /d D:\yanjiusheng\LLM\RAGQnASystem\RAGQnASystem-main
echo [1/3] Starting Neo4j Docker container...
docker start ragqna-neo4j

echo [2/3] Starting Ollama service...
start "" /min "E:\ollama\ollama.exe" serve

echo [3/3] Starting Streamlit page...
D:\anaconda3\envs\RAGQnASystem\Scripts\streamlit.exe run login.py
pause
