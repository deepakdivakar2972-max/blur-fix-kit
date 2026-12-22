@echo off
where py >nul 2>nul
if errorlevel 1 (python "%~dp0setup_windows.py" %*) else (py -3 "%~dp0setup_windows.py" %*)
