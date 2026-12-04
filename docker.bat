@echo off
rem Double-click to start GestureIT in Docker. From a terminal: docker.bat down / logs / rebuild
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0docker.ps1" %*
pause
