@echo off
rem VEXORA AI STUDIO 5.0 - liga o motor local de IA (127.0.0.1:8765)
cd /d "%~dp0"
where python >nul 2>nul
if %errorlevel%==0 (
  python engine\vexora_engine.py
) else (
  py engine\vexora_engine.py
)
pause
