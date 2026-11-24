"""Demo bước 4 trong kịch bản bảo vệ: nhiều sinh viên cùng giành CHỖ CUỐI của một lớp.

    python scripts/demo_concurrency.py                      # 5 sinh viên giành lớp ECO101.2026-1.02 (còn 1 chỗ)
    python scripts/demo_concurrency.py --lop INT202.2026-1.01 --sv SV001 SV004 SV005

Kết quả mong đợi: đúng 1 yêu cầu "Đăng ký thành công", các yêu cầu còn lại nhận "Lớp đã đầy".
Cần dữ liệu mẫu 02_seed_min.sql. Script xóa đăng ký cũ của lớp được chọn trước khi chạy.
"""
import argparse
import sys
import threading
import time
from pathlib import Path

import pymysql

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from config.env import db_config  # noqa: E402


def connect():
    return pymysql.connect(**db_config(), charset="utf8mb4", autocommit=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lop", default="ECO101.2026-1.02")
    ap.add_argument("--sv", nargs="+", default=["SV001", "SV002", "SV003", "SV004", "SV005"])
    args = ap.parse_args()

    setup = connect()
    cur = setup.cursor()
    cur.execute("DELETE FROM DANGKY WHERE MaLop = %s", (args.lop,))
    cur.execute("SELECT SiSoToiDa, SiSoHienTai FROM LOPHOCPHAN WHERE MaLop = %s", (args.lop,))
    toi_da, hien_tai = cur.fetchone()
    print(f"Lớp {args.lop}: {hien_tai}/{toi_da}. {len(args.sv)} sinh viên cùng bấm đăng ký...\n")

    barrier = threading.Barrier(len(args.sv))
    ket_qua = {}

    def worker(ma_sv):
        conn = connect()
        cur = conn.cursor()
        barrier.wait()                       # tất cả xuất phát cùng một lúc
        t0 = time.perf_counter()
        cur.execute("CALL sp_DangKyHocPhan(%s, %s, @kq, @tb)", (ma_sv, args.lop))
        cur.execute("SELECT @kq, @tb")
        kq, tb = cur.fetchone()
        ket_qua[ma_sv] = (kq, tb, time.perf_counter() - t0)
        conn.close()

    ths = [threading.Thread(target=worker, args=(sv,)) for sv in args.sv]
    [t.start() for t in ths]
    [t.join() for t in ths]

    for sv in args.sv:
        kq, tb, dt = ket_qua[sv]
        print(f"  {sv}: {'THÀNH CÔNG' if kq == 1 else 'bị từ chối '}  - {tb}   ({dt * 1000:.0f} ms)")
    cur.execute("SELECT SiSoHienTai FROM LOPHOCPHAN WHERE MaLop = %s", (args.lop,))
    si_so = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM DANGKY WHERE MaLop = %s", (args.lop,))
    so_dong = cur.fetchone()[0]
    print(f"\nSĩ số sau cùng: {si_so}/{toi_da} | số dòng DANGKY: {so_dong}")
    print("ĐÚNG: không vượt sĩ số, sĩ số khớp số dòng." if si_so == so_dong <= toi_da else "SAI: có vấn đề!")


if __name__ == "__main__":
    main()
