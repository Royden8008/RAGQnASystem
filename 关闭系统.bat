@echo off
echo [1/4] Stopping Streamlit page...
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":8501"') do (
    taskkill /PID %%a /F
)

echo [2/4] Stopping Ollama service...
taskkill /IM ollama.exe /F

echo [3/4] Stopping Neo4j Docker container...
docker stop ragqna-neo4j

echo [4/4] Stopping Milvus Docker containers...
docker stop milvus-standalone milvus-minio milvus-etcd

pause
