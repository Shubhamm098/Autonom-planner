@echo off
REM Autonomous AI Agent - Start Server
REM Sets UTF-8 encoding to support emoji in console output

SET PYTHONIOENCODING=utf-8
SET PYTHONUTF8=1

echo Starting Autonomous AI Agent...
echo Swagger UI will be available at: http://localhost:8000/docs
echo.

python -m uvicorn main:app --reload --host 0.0.0.0 --port 8000
