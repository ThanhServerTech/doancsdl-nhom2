"""Kiểm thử sp_DangKyHocPhan / sp_HuyDangKy / trigger trên dữ liệu mẫu 02_seed_min.sql.

Chạy (từ thư mục gốc repo, sau khi `python scripts/build_db.py --reset`):
    python -m unittest discover -s tests -v

TV3: thêm ca test mới vào đây (mỗi quy tắc nghiệp vụ trong đề cương nên có ít nhất 1 ca
"đúng" và 1 ca "sai"). Mỗi test tự dọn dữ liệu đăng ký học kỳ 2026-1 trước khi chạy.
"""
import sys
import threading
import unittest
from pathlib import Path

import pymysql

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from config.env import db_config  # noqa: E402


def connect():
    return pymysql.connect(**db_config(), charset="utf8mb4", autocommit=True)


def call(conn, sp, ma_sv, ma_lop):
    """Gọi SP đăng ký/hủy, trả về (ket_qua, thong_bao)."""
    with conn.cursor() as cur:
        cur.execute(f"CALL {sp}(%s, %s, @kq, @tb)", (ma_sv, ma_lop))
        cur.execute("SELECT @kq, @tb")
        return cur.fetchone()


class DangKyTestCase(unittest.TestCase):
    def setUp(self):
        self.conn = connect()
        self.cur = self.conn.cursor()
        # dọn mọi đăng ký của học kỳ 2026-1 (trigger tự giảm sĩ số) và lớp tạm của test
        self.cur.execute("DELETE FROM DIEM WHERE MaLop LIKE '%.2026-1.%'")   # điểm seed (FK tới DANGKY) phải xóa trước
        self.cur.execute("DELETE FROM DANGKY WHERE MaLop LIKE '%.2026-1.%'")
        self.cur.execute("DELETE FROM LOPHOCPHAN WHERE MaLop = 'TEST.2026-2.01'")

    def tearDown(self):
        self.assert_si_so_khop()   # quy tắc 8 luôn đúng sau mỗi test
        self.conn.close()

    # ---- tiện ích ---------------------------------------------------------
    def dk(self, ma_sv, ma_lop):
        return call(self.conn, "sp_DangKyHocPhan", ma_sv, ma_lop)

    def huy(self, ma_sv, ma_lop):
        return call(self.conn, "sp_HuyDangKy", ma_sv, ma_lop)

    def si_so(self, ma_lop):
        self.cur.execute("SELECT SiSoHienTai FROM LOPHOCPHAN WHERE MaLop=%s", (ma_lop,))
        return self.cur.fetchone()[0]

    def da_dang_ky(self, ma_sv, ma_lop):
        self.cur.execute("SELECT COUNT(*) FROM DANGKY WHERE MaSV=%s AND MaLop=%s", (ma_sv, ma_lop))
        return self.cur.fetchone()[0] == 1

    def assert_si_so_khop(self):
        self.cur.execute("""SELECT l.MaLop, l.SiSoHienTai, COUNT(d.MaSV)
                              FROM LOPHOCPHAN l LEFT JOIN DANGKY d ON d.MaLop = l.MaLop
                             GROUP BY l.MaLop, l.SiSoHienTai
                            HAVING l.SiSoHienTai <> COUNT(d.MaSV)""")
        self.assertEqual(self.cur.fetchall(), (), "SiSoHienTai lệch so với số bản ghi DANGKY")

    def assert_bi_chan(self, kq, tb, mau_thong_bao):
        self.assertEqual(kq, 0, f"Lẽ ra phải bị chặn, nhưng thành công: {tb}")
        self.assertIn(mau_thong_bao, tb)


class TestDangKy(DangKyTestCase):
    def test_dang_ky_thanh_cong_tang_si_so(self):
        kq, tb = self.dk("SV001", "INT201.2026-1.01")
        self.assertEqual((kq, tb), (1, "Đăng ký thành công"))
        self.assertTrue(self.da_dang_ky("SV001", "INT201.2026-1.01"))
        self.assertEqual(self.si_so("INT201.2026-1.01"), 1)

    def test_khong_ton_tai(self):
        self.assert_bi_chan(*self.dk("SV999", "INT201.2026-1.01"), "Sinh viên không tồn tại")
        self.assert_bi_chan(*self.dk("SV001", "XXX.2026-1.01"), "Lớp học phần không tồn tại")

    def test_ngoai_thoi_gian_dang_ky(self):          # quy tắc 1
        self.cur.execute("""INSERT INTO LOPHOCPHAN (MaLop, MaMon, MaHK, MaGV, Nhom, SiSoToiDa)
                            VALUES ('TEST.2026-2.01', 'ECO101', '2026-2', 'GV03', 9, 10)""")
        self.assert_bi_chan(*self.dk("SV001", "TEST.2026-2.01"), "Ngoài thời gian đăng ký")
        self.cur.execute("DELETE FROM LOPHOCPHAN WHERE MaLop = 'TEST.2026-2.01'")

    def test_lop_day(self):                           # quy tắc 2
        self.assertEqual(self.dk("SV001", "INT202.2026-1.01")[0], 1)
        self.assertEqual(self.dk("SV004", "INT202.2026-1.01")[0], 1)
        self.assert_bi_chan(*self.dk("SV005", "INT202.2026-1.01"), "Lớp đã đầy")
        self.assertEqual(self.si_so("INT202.2026-1.01"), 2)

    def test_thieu_mon_tien_quyet(self):              # quy tắc 3
        # SV002 từng rớt INT101 (3.0) nên chưa "đạt" tiên quyết của INT201
        self.assert_bi_chan(*self.dk("SV002", "INT201.2026-1.01"), "Chưa đạt môn tiên quyết: INT101")
        # SV003 chưa học gì
        self.assert_bi_chan(*self.dk("SV003", "INT301.2026-1.01"), "Chưa đạt môn tiên quyết: INT202")

    def test_trung_lich(self):                        # quy tắc 4
        self.assertEqual(self.dk("SV001", "INT201.2026-1.01")[0], 1)   # thứ 3, tiết 1-3
        self.assert_bi_chan(*self.dk("SV001", "INT202.2026-1.02"), "Trùng lịch học")   # thứ 3, tiết 3-5

    def test_khong_trung_lich_khi_tiet_ke_nhau(self):
        # ECO101.01: thứ 5 tiết 1-3 ; ECO102.01: thứ 5 tiết 6-8 -> không giao nhau
        self.assertEqual(self.dk("SV001", "ECO101.2026-1.01")[0], 1)
        self.assertEqual(self.dk("SV001", "ECO102.2026-1.01")[0], 1)

    def test_vuot_tin_chi(self):                      # quy tắc 5 (học kỳ 2026-1 giới hạn 9 tín chỉ)
        for lop in ("INT201.2026-1.01", "INT202.2026-1.01", "ECO101.2026-1.01"):
            self.assertEqual(self.dk("SV001", lop)[0], 1, lop)
        self.assert_bi_chan(*self.dk("SV001", "ECO102.2026-1.01"), "Vượt giới hạn 9 tín chỉ")

    def test_trung_mon_va_mon_da_dat(self):           # quy tắc 6
        self.assertEqual(self.dk("SV001", "INT201.2026-1.01")[0], 1)
        self.assert_bi_chan(*self.dk("SV001", "INT201.2026-1.01"), "Đã đăng ký môn này")
        self.assert_bi_chan(*self.dk("SV001", "INT101.2026-1.01"), "Đã đạt môn này")

    def test_hoc_lai_mon_da_rot(self):                # rớt thì được học lại
        self.assertEqual(self.dk("SV002", "INT101.2026-1.01")[0], 1)

    def test_that_bai_khong_de_lai_dau_vet(self):     # lỗi => ROLLBACK, dữ liệu không đổi
        self.dk("SV002", "INT201.2026-1.01")
        self.assertFalse(self.da_dang_ky("SV002", "INT201.2026-1.01"))
        self.assertEqual(self.si_so("INT201.2026-1.01"), 0)


class TestHuyDangKy(DangKyTestCase):
    def test_huy_thanh_cong_giam_si_so(self):
        self.dk("SV001", "INT201.2026-1.01")
        kq, tb = self.huy("SV001", "INT201.2026-1.01")
        self.assertEqual((kq, tb), (1, "Hủy đăng ký thành công"))
        self.assertEqual(self.si_so("INT201.2026-1.01"), 0)

    def test_huy_khi_chua_dang_ky(self):
        self.assert_bi_chan(*self.huy("SV001", "INT201.2026-1.01"), "chưa đăng ký")

    def test_khong_huy_khi_da_co_diem(self):
        self.assert_bi_chan(*self.huy("SV001", "INT101.2025-2.01"), "Đã có điểm")
        self.assertTrue(self.da_dang_ky("SV001", "INT101.2025-2.01"))


class TestTrigger(DangKyTestCase):
    """Trigger phải chặn cả khi chèn THẲNG bằng SQL, không qua stored procedure."""

    def test_chen_thang_vao_lop_day(self):
        self.dk("SV001", "INT202.2026-1.01")
        self.dk("SV004", "INT202.2026-1.01")
        with self.assertRaises(pymysql.MySQLError) as ctx:
            self.cur.execute("INSERT INTO DANGKY (MaSV, MaLop) VALUES ('SV005', 'INT202.2026-1.01')")
        self.assertIn("Lớp đã đầy", str(ctx.exception))

    def test_chen_thang_ngoai_thoi_gian(self):
        self.cur.execute("""INSERT INTO LOPHOCPHAN (MaLop, MaMon, MaHK, MaGV, Nhom, SiSoToiDa)
                            VALUES ('TEST.2026-2.01', 'ECO101', '2026-2', 'GV03', 9, 10)""")
        with self.assertRaises(pymysql.MySQLError) as ctx:
            self.cur.execute("INSERT INTO DANGKY (MaSV, MaLop) VALUES ('SV001', 'TEST.2026-2.01')")
        self.assertIn("Ngoài thời gian đăng ký", str(ctx.exception))
        self.cur.execute("DELETE FROM LOPHOCPHAN WHERE MaLop = 'TEST.2026-2.01'")


class TestDongThoi(DangKyTestCase):
    def chay_song_song(self, cac_yeu_cau):
        """cac_yeu_cau: list[(ma_sv, ma_lop)] - mỗi yêu cầu một kết nối + một luồng, xuất phát cùng lúc."""
        ket_qua = [None] * len(cac_yeu_cau)
        barrier = threading.Barrier(len(cac_yeu_cau))

        def worker(i, ma_sv, ma_lop):
            conn = connect()
            try:
                barrier.wait()
                ket_qua[i] = call(conn, "sp_DangKyHocPhan", ma_sv, ma_lop)
            finally:
                conn.close()

        ths = [threading.Thread(target=worker, args=(i, sv, lop)) for i, (sv, lop) in enumerate(cac_yeu_cau)]
        [t.start() for t in ths]
        [t.join() for t in ths]
        return ket_qua

    def test_nhieu_sinh_vien_gianh_cho_cuoi(self):
        lop = "ECO101.2026-1.02"                      # chỉ còn 1 chỗ
        kq = self.chay_song_song([(f"SV00{i}", lop) for i in range(1, 6)])
        so_thanh_cong = sum(1 for k in kq if k[0] == 1)
        self.assertEqual(so_thanh_cong, 1, kq)
        self.assertTrue(all("Lớp đã đầy" in k[1] for k in kq if k[0] == 0), kq)
        self.assertEqual(self.si_so(lop), 1)

    def test_mot_sinh_vien_dang_ky_hai_lop_trung_lich_cung_luc(self):
        kq = self.chay_song_song([("SV001", "INT201.2026-1.01"), ("SV001", "INT202.2026-1.02")])
        self.assertEqual(sum(1 for k in kq if k[0] == 1), 1, kq)


if __name__ == "__main__":
    unittest.main(verbosity=2)
