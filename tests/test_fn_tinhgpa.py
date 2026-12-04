"""Kiểm thử fn_QuyDoiDiem4 và fn_TinhGPA (TV1).

Quy ước GPA của nhóm (ghi trong database/03_functions.sql, phải ghi vào báo cáo):
  - thang 4 theo thang điểm chữ A/B+/B/C+/C/D+/D/F; mốc đạt 4.0;
  - mỗi môn chỉ tính một lần, lấy điểm tổng kết CAO NHẤT trong các lần học;
  - môn chưa có DiemTongKet không được tính.

Dữ liệu mẫu 02_seed_min.sql (lịch sử học kỳ 2025-2, môn INT101 3 tín chỉ):
  SV001 7.60 -> B 3.0 | SV002 3.00 -> F 0.0 | SV003 chưa học | SV004 8.00 -> B+ 3.5 | SV005 5.40 -> D+ 1.5

Các ca cần thêm điểm dùng lớp học kỳ 2026-1 (đang mở đăng ký) và tự dọn trong setUp/tearDown.
Điểm thêm vào luôn "khớp công thức" (DiemTongKet = TyLe*QT + (1-TyLe)*Thi) nên ca test vẫn đúng
cả khi chưa có trigger trg_TinhDiemTongKet (TV2) lẫn khi đã có.
"""
import sys
import unittest
from decimal import Decimal
from pathlib import Path

import pymysql

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from config.env import db_config  # noqa: E402


def connect():
    return pymysql.connect(**db_config(), charset="utf8mb4", autocommit=True)


def call(conn, sp, ma_sv, ma_lop):
    with conn.cursor() as cur:
        cur.execute(f"CALL {sp}(%s, %s, @kq, @tb)", (ma_sv, ma_lop))
        cur.execute("SELECT @kq, @tb")
        return cur.fetchone()


class TestQuyDoiDiem4(unittest.TestCase):
    """Bảng quy đổi 10 -> 4 tại các điểm biên (ngay trên và ngay dưới mỗi mốc)."""
    BANG = [
        ("10", "4.0"), ("8.5", "4.0"), ("8.49", "3.5"), ("8.0", "3.5"), ("7.99", "3.0"),
        ("7.0", "3.0"), ("6.99", "2.5"), ("6.5", "2.5"), ("6.49", "2.0"), ("5.5", "2.0"),
        ("5.49", "1.5"), ("5.0", "1.5"), ("4.99", "1.0"), ("4.0", "1.0"), ("3.99", "0.0"),
        ("0", "0.0"),
    ]

    def setUp(self):
        self.conn = connect()
        self.cur = self.conn.cursor()

    def tearDown(self):
        self.conn.close()

    def test_diem_bien(self):
        for diem, mong_doi in self.BANG:
            with self.subTest(diem=diem):
                self.cur.execute("SELECT fn_QuyDoiDiem4(%s)", (Decimal(diem),))
                self.assertEqual(self.cur.fetchone()[0], Decimal(mong_doi))

    def test_null(self):
        self.cur.execute("SELECT fn_QuyDoiDiem4(NULL)")
        self.assertIsNone(self.cur.fetchone()[0])


class TestTinhGPA(unittest.TestCase):
    def setUp(self):
        self.conn = connect()
        self.cur = self.conn.cursor()
        self.don_dep()

    def tearDown(self):
        self.don_dep()
        self.conn.close()

    def don_dep(self):
        """DIEM rồi mới tới DANGKY (khóa ngoại). Chỉ đụng lớp học kỳ 2026-1, không đụng lịch sử 2025-2."""
        self.cur.execute("DELETE FROM DIEM WHERE MaLop LIKE '%.2026-1.%'")
        self.cur.execute("DELETE FROM DANGKY WHERE MaLop LIKE '%.2026-1.%'")

    # ---- tiện ích ---------------------------------------------------------
    def gpa(self, ma_sv):
        self.cur.execute("SELECT fn_TinhGPA(%s)", (ma_sv,))
        return self.cur.fetchone()[0]

    def dang_ky(self, ma_sv, ma_lop):
        kq, tb = call(self.conn, "sp_DangKyHocPhan", ma_sv, ma_lop)
        self.assertEqual(kq, 1, f"đăng ký {ma_sv} vào {ma_lop} thất bại: {tb}")

    def them_diem(self, ma_sv, ma_lop, qt, thi, tong_ket):
        self.cur.execute("INSERT INTO DIEM (MaSV, MaLop, DiemQuaTrinh, DiemThi, DiemTongKet) "
                         "VALUES (%s, %s, %s, %s, %s)", (ma_sv, ma_lop, qt, thi, tong_ket))

    # ---- các ca -----------------------------------------------------------
    def test_du_lieu_mau(self):
        mong_doi = {"SV001": "3.00", "SV002": "0.00", "SV004": "3.50", "SV005": "1.50"}
        for ma_sv, gpa in mong_doi.items():
            with self.subTest(ma_sv=ma_sv):
                self.assertEqual(self.gpa(ma_sv), Decimal(gpa))

    def test_chua_co_diem_hoac_khong_ton_tai_tra_null(self):
        self.assertIsNone(self.gpa("SV003"))           # chưa học môn nào
        self.assertIsNone(self.gpa("KHONGCO"))         # không có sinh viên này

    def test_trong_so_theo_tin_chi(self):
        # SV001: INT101 7.60 (3 TC) -> 3.0 ; INT202 9.00 (3 TC) -> 4.0 ; INT301 5.00 (2 TC) -> 1.5
        # GPA có trọng số = (3.0*3 + 4.0*3 + 1.5*2) / 8 = 3.00 ; trung bình thường = 2.83 (SAI)
        self.dang_ky("SV001", "INT202.2026-1.01")
        self.them_diem("SV001", "INT202.2026-1.01", 9, 9, "9.00")      # INT202: TyLe 0.40
        self.dang_ky("SV001", "INT301.2026-1.01")                      # tiên quyết INT202 đã đạt
        self.them_diem("SV001", "INT301.2026-1.01", 5, 5, "5.00")      # INT301: TyLe 0.50
        self.assertEqual(self.gpa("SV001"), Decimal("3.00"))

    def test_hoc_lai_lay_diem_cao_nhat(self):
        # SV002 rớt INT101 (3.00 -> 0.0) rồi học lại được 8.00 (-> 3.5).
        # Mỗi môn tính một lần, lấy lần cao nhất: GPA = 3.50 (nếu tính cả hai lần sẽ là 1.75)
        self.assertEqual(self.gpa("SV002"), Decimal("0.00"))
        self.dang_ky("SV002", "INT101.2026-1.01")
        self.them_diem("SV002", "INT101.2026-1.01", 8, 8, "8.00")      # INT101: TyLe 0.40
        self.assertEqual(self.gpa("SV002"), Decimal("3.50"))

    def test_mon_chua_du_diem_khong_duoc_tinh(self):
        # Môn mới mới có điểm quá trình, chưa có điểm thi -> DiemTongKet NULL -> không được tính.
        # (a) SV001 đang có GPA 3.00: môn dở dang không được kéo GPA xuống (nếu tính nhầm: 9.0/6 = 1.50)
        self.dang_ky("SV001", "ECO101.2026-1.01")
        self.them_diem("SV001", "ECO101.2026-1.01", 8, None, None)
        self.assertEqual(self.gpa("SV001"), Decimal("3.00"))
        # (b) sinh viên chỉ có môn dở dang -> chưa có GPA
        self.dang_ky("SV003", "ECO101.2026-1.01")
        self.them_diem("SV003", "ECO101.2026-1.01", 8, None, None)
        self.assertIsNone(self.gpa("SV003"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
