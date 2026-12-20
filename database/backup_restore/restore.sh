#!/usr/bin/env bash
# Lop boc cho backup_restore.py (restore). Chay tu bat ky thu muc nao.
exec python3 "$(dirname "$0")/backup_restore.py" restore "$@"
