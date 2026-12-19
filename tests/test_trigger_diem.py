"""Kiểm thử trg_TinhDiemTongKet_Insert/_Update (và hàm fn_TinhDiemTongKet) trên bảng DIEM (TV2).

Công thức: DiemTongKet = ROUND(TyLe*QuaTrinh + (1-TyLe)*Thi, 2), TyLe = MONHOC.TyLeQuaTrinh.
Dữ liệu mẫu: INT101 TyLe 0.40 | ECO101 TyLe 0.30 | INT301 TyLe 0.50.

Test dùng SV003 (chưa học môn nào) đăng ký vào INT101.2026-1.01 và ECO101.2026-1.01 bằng
sp_DangKyHocPhan, rồi nhập điểm trực tiếp vào DIEM. Mọi dữ liệu đều được dọn trong setUp/tearDown.
"""
import sys
import unittest
from decimal import Decimal
from pathlib import Path

import pymysql

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from config.env import db_config  # noqa: E402

SV = "SV003"
LOP_INT101 = "INT101.2026-1.01"     # TyLe 0.40
LOP_ECO101 = "ECO101.2026-1.01"     # TyLe 0.30


def connect():
    return pymysql.connect(**db_config(), charset="utf8mb4", autocommit=True)


class TestTriggerDiem(unittest.TestCase):
    def setUp(self):
        self.conn = connect()
        self.cur = self.conn.cursor()
        self.don()
        for lop in (LOP_INT101, LOP_ECO101):
            self.cur.execute("CALL sp_DangKyHocPhan(%s, %s, @kq, @tb)", (SV, lop))
            self.cur.execute("SELECT @kq, @tb")
            kq, tb = self.cur.fetchone()
            self.assertEqual(kq, 1, f"đăng ký {SV} vào {lop} thất bại: {tb}")

    def tearDown(self):
        self.don()
        self.conn.close()

    def don(self):
        self.cur.execute("DELETE FROM DIEM WHERE MaSV = %s", (SV,))
        self.cur.execute("DELETE FROM DANGKY WHERE MaSV = %s AND MaLop LIKE '%%.2026-1.%%'", (SV,))

    # ---- tiện ích -----------------------------------------------------------
    def them(self, lop, qt, thi, tong_ket=None):
        self.cur.execute("INSERT INTO DIEM (MaSV, MaLop, DiemQuaTrinh, DiemThi, DiemTongKet) VALUES (%s,%s,%s,%s,%s)",
                         (SV, lop, qt, thi, tong_ket))

    def tong_ket(self, lop):
        self.cur.execute("SELECT DiemTongKet FROM DIEM WHERE MaSV = %s AND MaLop = %s", (SV, lop))
        return self.cur.fetchone()[0]

    def assert_bi_chan(self, ham, mau):
        with self.assertRaises(pymysql.MySQLError) as ctx:
            ham()
        self.assertIn(mau, str(ctx.exception))

    # ---- INSERT -------------------------------------------------------------
    def test_tinh_dung_theo_ty_le_cua_mon(self):
        self.them(LOP_INT101, 7, 8)                       # 0.4*7 + 0.6*8 = 7.60
        self.them(LOP_ECO101, 7, 8)                       # 0.3*7 + 0.7*8 = 7.70 (cùng điểm nhưng khác tỷ lệ)
        self.assertEqual(self.tong_ket(LOP_INT101), Decimal("7.60"))
        self.assertEqual(self.tong_ket(LOP_ECO101), Decimal("7.70"))

    def test_lam_tron_2_chu_so_len_o_nua(self):
        # ECO101: 0.3*0.50 + 0.7*0.05 = 0.185 -> làm tròn 0.19 (không phải 0.18)
        self.them(LOP_ECO101, "0.50", "0.05")
        self.assertEqual(self.tong_ket(LOP_ECO101), Decimal("0.19"))

    def test_bien_0_va_10(self):
        self.them(LOP_INT101, 0, 0)
        self.them(LOP_ECO101, 10, 10)
        self.assertEqual(self.tong_ket(LOP_INT101), Decimal("0.00"))
        self.assertEqual(self.tong_ket(LOP_ECO101), Decimal("10.00"))

    def test_thieu_mot_diem_thi_tong_ket_null(self):
        self.them(LOP_INT101, 8, None)
        self.them(LOP_ECO101, None, 9)
        self.assertIsNone(self.tong_ket(LOP_INT101))
        self.assertIsNone(self.tong_ket(LOP_ECO101))

    def test_chua_co_diem_nao_tong_ket_null(self):
        self.them(LOP_INT101, None, None)
        self.assertIsNone(self.tong_ket(LOP_INT101))

    def test_khong_duoc_tu_dat_tong_ket(self):
        self.them(LOP_INT101, 7, 8, "10.00")              # cố tình nhập 10.00
        self.assertEqual(self.tong_ket(LOP_INT101), Decimal("7.60"))
        self.them(LOP_ECO101, 8, None, "9.00")            # chưa đủ điểm mà tự đặt tổng kết
        self.assertIsNone(self.tong_ket(LOP_ECO101))

    def test_diem_ngoai_khoang_bi_chan_thong_bao_tieng_viet(self):
        self.assert_bi_chan(lambda: self.them(LOP_INT101, 11, 5), "Điểm quá trình phải nằm trong khoảng 0 đến 10")
        self.assert_bi_chan(lambda: self.them(LOP_INT101, 5, "10.01"), "Điểm thi phải nằm trong khoảng 0 đến 10")
        self.assert_bi_chan(lambda: self.them(LOP_INT101, -1, 5), "Điểm quá trình phải nằm trong khoảng 0 đến 10")
        self.assert_bi_chan(lambda: self.them(LOP_INT101, 5, -0.5), "Điểm thi phải nằm trong khoảng 0 đến 10")

    def test_diem_ngoai_khoang_khong_de_lai_dau_vet(self):
        self.assert_bi_chan(lambda: self.them(LOP_INT101, 11, 5), "Điểm quá trình")
        self.cur.execute("SELECT COUNT(*) FROM DIEM WHERE MaSV = %s", (SV,))
        self.assertEqual(self.cur.fetchone()[0], 0)

    def test_chua_dang_ky_van_bi_khoa_ngoai_chan(self):
        with self.assertRaises(pymysql.MySQLError) as ctx:
            self.cur.execute("INSERT INTO DIEM (MaSV, MaLop, DiemQuaTrinh, DiemThi) VALUES (%s, 'INT301.2026-1.01', 5, 5)", (SV,))
        self.assertEqual(ctx.exception.args[0], 1452)

    # ---- UPDATE -------------------------------------------------------------
    def test_nhap_thi_sau_thi_tong_ket_duoc_tinh(self):
        self.them(LOP_INT101, 7, None)
        self.assertIsNone(self.tong_ket(LOP_INT101))
        self.cur.execute("UPDATE DIEM SET DiemThi = 8 WHERE MaSV = %s AND MaLop = %s", (SV, LOP_INT101))
        self.assertEqual(self.tong_ket(LOP_INT101), Decimal("7.60"))

    def test_sua_diem_tinh_lai(self):
        self.them(LOP_INT101, 7, 8)
        self.cur.execute("UPDATE DIEM SET DiemQuaTrinh = 10 WHERE MaSV = %s AND MaLop = %s", (SV, LOP_INT101))
        self.assertEqual(self.tong_ket(LOP_INT101), Decimal("8.80"))      # 0.4*10 + 0.6*8 = 4 + 4.8

    def test_xoa_diem_thi_tong_ket_ve_null(self):
        self.them(LOP_INT101, 7, 8)
        self.cur.execute("UPDATE DIEM SET DiemThi = NULL WHERE MaSV = %s AND MaLop = %s", (SV, LOP_INT101))
        self.assertIsNone(self.tong_ket(LOP_INT101))

    def test_sua_truc_tiep_tong_ket_bi_ghi_de(self):
        self.them(LOP_INT101, 7, 8)
        self.cur.execute("UPDATE DIEM SET DiemTongKet = 10 WHERE MaSV = %s AND MaLop = %s", (SV, LOP_INT101))
        self.assertEqual(self.tong_ket(LOP_INT101), Decimal("7.60"))

    def test_update_diem_ngoai_khoang_bi_chan_va_giu_nguyen_du_lieu(self):
        self.them(LOP_INT101, 7, 8)
        self.assert_bi_chan(lambda: self.cur.execute(
            "UPDATE DIEM SET DiemThi = 12 WHERE MaSV = %s AND MaLop = %s", (SV, LOP_INT101)),
            "Điểm thi phải nằm trong khoảng 0 đến 10")
        self.assertEqual(self.tong_ket(LOP_INT101), Decimal("7.60"))

    # ---- Tích hợp với fn_TinhGPA / fn_DaDatMon -------------------------------
    def test_gpa_dung_khi_nhap_diem_qua_trigger(self):
        # SV003 chưa có điểm nào -> GPA NULL. Nhập 7/8 (7.60 -> B 3.0), môn ECO101 chưa thi không được tính.
        self.cur.execute("SELECT fn_TinhGPA(%s)", (SV,))
        self.assertIsNone(self.cur.fetchone()[0])
        self.them(LOP_INT101, 7, 8)
        self.them(LOP_ECO101, 9, None)
        self.cur.execute("SELECT fn_TinhGPA(%s)", (SV,))
        self.assertEqual(self.cur.fetchone()[0], Decimal("3.00"))

    def test_nguong_dat_4_diem_cho_fn_dadatmon(self):
        # INT101 TyLe 0.4: QT 4 + Thi 4 -> 4.00 (đạt, ngưỡng >= 4.0); QT 3.9 + Thi 3.9 -> 3.90 (chưa đạt)
        self.them(LOP_INT101, 4, 4)
        self.cur.execute("SELECT fn_DaDatMon(%s, 'INT101')", (SV,))
        self.assertEqual(self.cur.fetchone()[0], 1)
        self.cur.execute("UPDATE DIEM SET DiemQuaTrinh = 3.9, DiemThi = 3.9 WHERE MaSV = %s AND MaLop = %s", (SV, LOP_INT101))
        self.cur.execute("SELECT fn_DaDatMon(%s, 'INT101')", (SV,))
        self.assertEqual(self.cur.fetchone()[0], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
