@echo off
chcp 65001 >nul
cd /d "%~dp0"
where py >nul 2>nul && (py serve.py & goto :eof)
where python >nul 2>nul && (python serve.py & goto :eof)
echo Python n'est pas installe. Installez-le depuis https://www.python.org/downloads/ puis relancez.
pause
