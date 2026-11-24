"""Dựng lại CSDL từ các file trong database/ theo thứ tự 01 -> 09.

Chạy từ thư mục gốc của repo:
    python scripts/build_db.py            # chạy tất cả file, KHÔNG xóa DB cũ (có thể báo lỗi "đã tồn tại")
    python scripts/build_db.py --reset    # xóa DB dkhp rồi dựng lại từ đầu (dùng hằng ngày)
    python scripts/build_db.py --no-seed  # bỏ qua 02_seed_min.sql (khi dùng dữ liệu lớn của TV3)

Lý do có script này: mỗi người một máy, một MySQL riêng. Sau mỗi lần `git pull`
chỉ cần `--reset` là DB trên máy mình khớp với mã nguồn mới nhất của cả nhóm.
"""
import argparse
import sys
from pathlib import Path

import pymysql

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from config.env import db_config  # noqa: E402

SQL_DIR = ROOT / "database"


def split_statements(text):
    """Tách file SQL thành từng câu lệnh, hiểu lệnh DELIMITER của mysql client."""
    delimiter = ";"
    statements, buf = [], []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.upper().startswith("DELIMITER "):
            delimiter = stripped.split(None, 1)[1].strip()
            continue
        if not stripped or stripped.startswith("--"):
            continue
        buf.append(line)
        if stripped.endswith(delimiter):
            stmt = "\n".join(buf).rstrip()
            stmt = stmt[: -len(delimiter)].rstrip()
            if stmt:
                statements.append(stmt)
            buf = []
    tail = "\n".join(buf).strip()
    if tail:
        statements.append(tail)
    return statements


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reset", action="store_true", help="DROP DATABASE rồi dựng lại")
    ap.add_argument("--no-seed", action="store_true", help="bỏ qua 02_seed_min.sql")
    args = ap.parse_args()

    cfg = db_config()
    name = cfg.pop("database")
    conn = pymysql.connect(**cfg, charset="utf8mb4", autocommit=True)
    cur = conn.cursor()

    if args.reset:
        print(f"[reset] DROP DATABASE IF EXISTS {name}")
        cur.execute(f"DROP DATABASE IF EXISTS `{name}`")

    files = sorted(SQL_DIR.glob("0[0-9]_*.sql"))
    for f in files:
        if args.no_seed and "seed" in f.name:
            print(f"[skip ] {f.name}")
            continue
        stmts = split_statements(f.read_text(encoding="utf-8"))
        try:
            for s in stmts:
                cur.execute(s)
        except pymysql.MySQLError as e:
            print(f"[LỖI  ] {f.name}: {e}\n--- câu lệnh gây lỗi ---\n{s[:400]}")
            sys.exit(1)
        print(f"[ok   ] {f.name}  ({len(stmts)} câu lệnh)")
    conn.close()
    print("Xong. Kiểm tra tiến độ: python scripts/check_progress.py")


if __name__ == "__main__":
    main()
