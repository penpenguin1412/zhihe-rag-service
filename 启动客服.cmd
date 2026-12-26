@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONUTF8=1
if not exist ".venv\Scripts\python.exe" (
    py -3.11 -m venv .venv
    if errorlevel 1 goto failed
)
".venv\Scripts\python.exe" -c "from importlib.metadata import version; [version(pkg) for pkg in ('streamlit','chromadb','fastapi','langchain-core','sentence-transformers','pypdf','python-docx','torch','uvicorn')]" >nul 2>nul
if errorlevel 1 (
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 goto failed
)
set "MODE="
if /i "%~1"=="--no-browser" set "MODE=--no-browser"
".venv\Scripts\python.exe" run.py %MODE%
if errorlevel 1 goto failed
exit /b 0
:failed
echo 请检查 Python 3.11、依赖安装与本机端口状态。
pause
exit /b 1
