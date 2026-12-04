"""Kiểm tra tiến độ: đối chiếu các đối tượng CSDL ĐÃ CÓ THẬT trong MySQL với danh sách
trong đề cương (mục 4.3). Dùng để báo cáo giữa kỳ: "làm đến đâu rồi".

    python scripts/check_progress.py

Chỉ kiểm tra "đã tạo chưa", KHÔNG kiểm tra đúng/sai - đúng/sai do tests/ và buổi review chéo.
"""
import sys
from pathlib import Path

import pymysql

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from config.env import db_config  # noqa: E402

# (loại, tên, người phụ trách)
EXPECTED = [
    ("TABLE", t, "TV1") for t in (
        "KHOA", "SINHVIEN", "GIANGVIEN", "MONHOC", "MONTIENQUYET", "HOCKY",
        "PHONGHOC", "LOPHOCPHAN", "LICHHOC", "DANGKY", "DIEM", "TAIKHOAN")
] + [
    ("PROCEDURE", "sp_DangKyHocPhan", "TV1"),
    ("PROCEDURE", "sp_HuyDangKy", "TV1"),
] + [
    ("PROCEDURE", f"sp_{a}{b}", "TV1" if b == "SinhVien" else "TV3")   # 3 SP SinhVien: TV1 viết mẫu
    for b in ("SinhVien", "MonHoc", "LopHocPhan", "LichHoc")
    for a in ("Them", "Sua", "Xoa")
] + [
    ("PROCEDURE", "sp_NhapDiem", "TV3"),
    ("FUNCTION", "fn_TongTinChi", "TV3"),
    ("FUNCTION", "fn_DaQuaMonTienQuyet", "TV3"),
    ("FUNCTION", "fn_TrungLich", "TV3"),
    ("FUNCTION", "fn_TinhGPA", "TV1"),          # chuyển từ TV5 sang TV1
    ("FUNCTION", "fn_QuyDoiDiem4", "TV1"),
    ("TRIGGER", "trg_KiemTraSiSo", "TV2"),
    ("TRIGGER", "trg_CapNhatSiSo_Insert", "TV2"),
    ("TRIGGER", "trg_CapNhatSiSo_Delete", "TV2"),
    ("TRIGGER", "trg_KiemTraTaiKhoan_Insert", "TV2"),
    ("TRIGGER", "trg_KiemTraTaiKhoan_Update", "TV2"),
    ("TRIGGER", "trg_KiemTraLichPhongGV_Insert", "TV2"),
    ("TRIGGER", "trg_KiemTraLichPhongGV_Update", "TV2"),
    ("TRIGGER", "trg_TinhDiemTongKet_Insert", "TV2"),
    ("TRIGGER", "trg_TinhDiemTongKet_Update", "TV2"),
    ("VIEW", "vw_ThoiKhoaBieuSV", "TV5"),
    ("VIEW", "vw_LopConCho", "TV5"),
    ("VIEW", "vw_BangDiemSV", "TV5"),
    ("PROCEDURE", "sp_ThongKeSiSo", "TV5"),
    ("PROCEDURE", "sp_XepHangGPA", "TV5"),
    ("INDEX", "idx_* (>=3 index tự tạo)", "TV2"),
    ("ROLE", "role_sinhvien", "TV2"),
    ("ROLE", "role_giangvien", "TV2"),
    ("ROLE", "role_admin", "TV2"),
]


def existing(cur, db):
    have = set()
    cur.execute("SELECT TABLE_NAME FROM information_schema.TABLES "
                "WHERE TABLE_SCHEMA=%s AND TABLE_TYPE='BASE TABLE'", (db,))
    have |= {("TABLE", r[0].upper()) for r in cur.fetchall()}
    cur.execute("SELECT TABLE_NAME FROM information_schema.VIEWS WHERE TABLE_SCHEMA=%s", (db,))
    have |= {("VIEW", r[0].lower()) for r in cur.fetchall()}
    cur.execute("SELECT ROUTINE_TYPE, ROUTINE_NAME FROM information_schema.ROUTINES "
                "WHERE ROUTINE_SCHEMA=%s", (db,))
    have |= {(r[0], r[1].lower()) for r in cur.fetchall()}
    cur.execute("SELECT TRIGGER_NAME FROM information_schema.TRIGGERS WHERE TRIGGER_SCHEMA=%s", (db,))
    have |= {("TRIGGER", r[0].lower()) for r in cur.fetchall()}
    cur.execute("SELECT COUNT(DISTINCT TABLE_NAME, INDEX_NAME) FROM information_schema.STATISTICS "
                "WHERE TABLE_SCHEMA=%s AND INDEX_NAME LIKE 'idx\\_%%'", (db,))
    n_idx = cur.fetchone()[0]
    return have, n_idx


def roles(cur):
    try:
        cur.execute("SELECT User FROM mysql.user WHERE User LIKE 'role\\_%%'")
        return {r[0].lower() for r in cur.fetchall()}
    except pymysql.MySQLError:
        return None  # không đủ quyền đọc mysql.user


def main():
    cfg = db_config()
    db = cfg.pop("database")
    conn = pymysql.connect(**cfg, database=db, charset="utf8mb4")
    cur = conn.cursor()
    have, n_idx = existing(cur, db)
    role_set = roles(cur)

    per_owner = {}
    print(f"{'Người làm':<10}{'Loại':<11}{'Đối tượng':<42}Trạng thái")
    print("-" * 74)
    for kind, name, owner in EXPECTED:
        if kind == "INDEX":
            ok = n_idx >= 3
        elif kind == "ROLE":
            ok = None if role_set is None else name in role_set
        elif kind == "TABLE":
            ok = (kind, name) in have
        else:
            ok = (kind, name.lower()) in have
        mark = "xong" if ok else ("?" if ok is None else "CHƯA")
        print(f"{owner:<10}{kind:<11}{name:<42}{mark}")
        d = per_owner.setdefault(owner, [0, 0])
        d[1] += 1
        d[0] += 1 if ok else 0

    print("\nTỔNG KẾT")
    done = total = 0
    for owner in sorted(per_owner):
        a, b = per_owner[owner]
        done += a
        total += b
        print(f"  {owner}: {a}/{b}  ({100 * a // b}%)")
    print(f"  Cả nhóm: {done}/{total}  ({100 * done // total}%)  - mới tính phần CSDL, chưa tính ứng dụng/báo cáo")
    conn.close()


if __name__ == "__main__":
    main()
