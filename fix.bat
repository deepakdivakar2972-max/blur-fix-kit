@echo off
setlocal
if not defined BLURFIX_HOME set "BLURFIX_HOME=%USERPROFILE%\.blurfix"
if not exist "%BLURFIX_HOME%\v\Scripts\python.exe" (echo Run setup.bat first& exit /b 1)
"%BLURFIX_HOME%\v\Scripts\python.exe" "%~dp0fix.py" %*
