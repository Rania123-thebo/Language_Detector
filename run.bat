@echo off
cd /d "%~dp0"
where py >nul 2>nul && (py app.py & goto :eof)
python app.py
pause
