@echo off
rem Lop boc cho backup_restore.py (backup). Chay trong Command Prompt tai thu muc goc repo.
set PYTHONIOENCODING=utf-8
python "%~dp0backup_restore.py" backup %*
