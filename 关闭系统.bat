@echo off
echo [1/3] Stopping Streamlit page...
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":8501"') do (
    taskkill /PID %%a /F
)

echo [2/3] Stopping Ollama service...
taskkill /IM ollama.exe /F

echo [3/3] Stopping Neo4j Docker container...
docker stop ragqna-neo4j

pause
