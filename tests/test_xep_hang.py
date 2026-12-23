"""Kiểm thử sp_XepHangGPA (TV5 viết, TV2 sửa lỗi 3587 trên MySQL mới): xếp hạng GPA toàn trường và theo khoa.

Thủ tục tính GPA ra bảng tạm rồi RANK() theo cột GPA, không xếp hạng trực tiếp theo lời gọi fn_TinhGPA.
Thứ hạng kỳ vọng được tính lại bằng Python từ chính cột GPA mà thủ tục trả về, nên test không phụ thuộc dữ liệu mẫu.
"""
import sys
import unittest
from pathlib import Path

import pymysql

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from config.env import db_config  # noqa: E402

SV_A, SV_B, SV_C = "TESTXH01", "TESTXH02", "TESTXH03"      # sinh viên tạm: A và B đồng hạng, C chưa có điểm
LOP = "INT101.2026-1.01"


def connect():
    return pymysql.connect(**db_config(), charset="utf8mb4", autocommit=True)


def hang_ky_vong(gpa_list):
    """RANK(): hạng = 1 + số sinh viên có GPA lớn hơn; các GPA NULL cùng hạng, đứng sau mọi GPA có giá trị."""
    co_diem = [g for g in gpa_list if g is not None]
    return [(1 + sum(1 for x in co_diem if x > g)) if g is not None else len(co_diem) + 1 for g in gpa_list]


class TestXepHangGPA(unittest.TestCase):
    def setUp(self):
        self.conn = connect()
        self.cur = self.conn.cursor()
        self.don()
        self.cur.execute("SELECT MaKhoa FROM KHOA ORDER BY MaKhoa LIMIT 1")
        self.khoa = self.cur.fetchone()[0]
        for ma in (SV_A, SV_B, SV_C):
            self.cur.execute("INSERT INTO SINHVIEN (MaSV, HoTen, NgaySinh, GioiTinh, Email, NamNhapHoc, MaKhoa) "
                             "VALUES (%s, %s, '2005-01-01', 'Nam', %s, 2025, %s)",
                             (ma, f"Test XepHang {ma[-2:]}", f"{ma.lower()}@example.edu.vn", self.khoa))
        # A và B cùng đăng ký INT101.2026-1.01 với điểm giống hệt nhau => cùng GPA; C không có điểm
        self.cur.execute("SELECT MaLop FROM LOPHOCPHAN WHERE MaLop = %s", (LOP,))
        self.assertIsNotNone(self.cur.fetchone(), "thiếu lớp mẫu " + LOP)
        for ma in (SV_A, SV_B):
            self.cur.execute("SET foreign_key_checks = 0")
            self.cur.execute("INSERT INTO DANGKY (MaSV, MaLop) VALUES (%s, %s)", (ma, LOP))
            self.cur.execute("SET foreign_key_checks = 1")
            self.cur.execute("INSERT INTO DIEM (MaSV, MaLop, DiemQuaTrinh, DiemThi) VALUES (%s, %s, 8, 8)", (ma, LOP))

    def tearDown(self):
        self.don()
        self.conn.close()

    def don(self):
        self.cur.execute("DELETE FROM DIEM WHERE MaSV LIKE 'TESTXH%'")
        self.cur.execute("DELETE FROM DANGKY WHERE MaSV LIKE 'TESTXH%'")
        self.cur.execute("DELETE FROM SINHVIEN WHERE MaSV LIKE 'TESTXH%'")

    def xep_hang(self, ma_khoa=None):
        self.cur.execute("CALL sp_XepHangGPA(%s)", (ma_khoa,))
        cot = [d[0] for d in self.cur.description]
        hang = self.cur.fetchall()
        while self.cur.nextset():
            pass
        return cot, hang

    def test_cot_tra_ve_va_thu_hang_dung_toan_truong(self):
        cot, hang = self.xep_hang()
        self.assertEqual(cot, ["MaSV", "HoTen", "MaKhoa", "GPA", "XepHang"])
        gpa = [h[3] for h in hang]
        self.assertEqual([h[4] for h in hang], hang_ky_vong(gpa))
        self.assertEqual([h[4] for h in hang], sorted(h[4] for h in hang), "kết quả phải sắp theo hạng tăng dần")

    def test_dong_hang_cung_hang_va_hang_ke_tiep_nhay_coc(self):
        _, hang = self.xep_hang()
        theo_ma = {h[0]: h for h in hang}
        a, b, c = theo_ma[SV_A], theo_ma[SV_B], theo_ma[SV_C]
        self.assertEqual(a[3], b[3])                       # cùng GPA
        self.assertIsNotNone(a[3])
        self.assertEqual(a[4], b[4])                       # cùng hạng
        self.assertIsNone(c[3])                            # chưa có điểm
        so_co_diem = sum(1 for h in hang if h[3] is not None)
        self.assertEqual(c[4], so_co_diem + 1)             # sinh viên chưa có điểm đứng sau tất cả
        sau_dong_hang = [h[4] for h in hang if h[3] is not None and h[3] < a[3]]
        if sau_dong_hang:                                  # có người thấp hơn: hạng của họ phải nhảy cóc qua 2 người đồng hạng
            self.assertGreaterEqual(min(sau_dong_hang), a[4] + 2)

    def test_loc_theo_khoa_chi_xep_trong_khoa(self):
        cot, hang = self.xep_hang(self.khoa)
        self.assertTrue(hang)
        self.assertTrue(all(h[2] == self.khoa for h in hang))
        self.assertEqual([h[4] for h in hang], hang_ky_vong([h[3] for h in hang]))
        ma_trong_khoa = {h[0] for h in hang}
        self.assertLessEqual({SV_A, SV_B, SV_C}, ma_trong_khoa)

    def test_khoa_khong_ton_tai_tra_ve_rong(self):
        _, hang = self.xep_hang("KHONG_CO")
        self.assertEqual(hang, ())

    def test_goi_nhieu_lan_trong_mot_ket_noi_khong_vuong_bang_tam(self):
        for _ in range(3):
            _, hang = self.xep_hang()
            self.assertTrue(hang)
        self.xep_hang(self.khoa)                           # đổi tham số giữa các lần gọi vẫn được

    def test_khong_de_lai_bang_tam_va_khong_commit_ngam(self):
        self.xep_hang()
        with self.assertRaises(pymysql.MySQLError) as ctx:
            self.cur.execute("SELECT * FROM tmp_xephang_gpa")        # bảng tạm đã bị xóa
        self.assertEqual(ctx.exception.args[0], 1146)
        # thủ tục không được COMMIT ngầm giao dịch của người gọi
        self.cur.execute("SET autocommit = 0")
        self.cur.execute("UPDATE SINHVIEN SET HoTen = 'Da Sua Tam' WHERE MaSV = %s", (SV_C,))
        self.xep_hang()
        self.cur.execute("ROLLBACK")
        self.cur.execute("SET autocommit = 1")
        self.cur.execute("SELECT HoTen FROM SINHVIEN WHERE MaSV = %s", (SV_C,))
        self.assertEqual(self.cur.fetchone()[0], "Test XepHang 03")


if __name__ == "__main__":
    unittest.main(verbosity=2)
