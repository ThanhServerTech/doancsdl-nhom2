#!/usr/bin/env bash
# Lop boc cho backup_restore.py (restore). Chay tu bat ky thu muc nao.
# Git Bash tren Windows thuong chi co "python" (khong co "python3"), nen thu lan luot cac ten pho bien.
for PY in python3 python py; do
  if command -v "$PY" >/dev/null 2>&1 && "$PY" -c "import sys" >/dev/null 2>&1; then
    exec "$PY" "$(dirname "$0")/backup_restore.py" restore "$@"
  fi
done
echo "LOI: khong tim thay Python (python3 / python / py). Hay cai Python va them vao PATH." >&2
exit 1
