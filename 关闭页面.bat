@echo off
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":8501"') do (
    echo Stopping process %%a on port 8501...
    taskkill /PID %%a /F
)
pause
