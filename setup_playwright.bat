@echo off
REM Install Playwright browsers (run from project root with venv activated).
cd /d "%~dp0"
playwright install chromium
