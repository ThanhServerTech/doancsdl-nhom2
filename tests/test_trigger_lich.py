"""Kiểm thử trigger trg_KiemTraLichPhongGV_Insert/_Update trên LICHHOC (TV2).

Dữ liệu mẫu (02_seed_min.sql) học kỳ 2026-1 dùng làm "nền" để va chạm:
  INT101.2026-1.01  GV01  phòng A101  thứ 2  tiết 1-3
  ECO101.2026-1.01  GV03  phòng B201  thứ 5  tiết 1-3
Test tự tạo các lớp tạm TLICH.* (giảng viên GV03) rồi xếp lịch thử cho chúng, nên mỗi ca chỉ
va chạm đúng một thứ (phòng HOẶC giảng viên) và luôn được dọn sạch.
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


LOP_A = "TLICH.2026-1.01"   # học kỳ 2026-1, GV03, sĩ số tối đa 10
LOP_B = "TLICH.2026-1.02"   # học kỳ 2026-1, GV03, sĩ số tối đa 100 (lớn hơn sức chứa A101 = 60)
LOP_C = "TLICH.2026-2.01"   # học kỳ 2026-2 (khác học kỳ), GV03
LOP_E = "TLICH.2026-1.04"   # học kỳ 2026-1, GV03 (CÙNG giảng viên với LOP_A), sĩ số tối đa 10
LOP_D = "TLICH.2026-1.03"   # học kỳ 2026-1, GV02 (khác giảng viên với LOP_A), sĩ số tối đa 10


class TestTriggerLich(unittest.TestCase):
    def setUp(self):
        self.conn = connect()
        self.cur = self.conn.cursor()
        self.don()
        self.cur.execute("""INSERT INTO LOPHOCPHAN (MaLop, MaMon, MaHK, MaGV, Nhom, SiSoToiDa) VALUES
                              (%s, 'ECO101', '2026-1', 'GV03', 91, 10),
                              (%s, 'ECO101', '2026-1', 'GV03', 92, 100),
                              (%s, 'ECO101', '2026-2', 'GV03', 93, 10),
                              (%s, 'ECO101', '2026-1', 'GV02', 94, 10),
                              (%s, 'ECO101', '2026-1', 'GV03', 95, 10)""", (LOP_A, LOP_B, LOP_C, LOP_D, LOP_E))

    def tearDown(self):
        self.don()
        self.conn.close()

    def don(self):
        for lop in (LOP_A, LOP_B, LOP_C, LOP_D, LOP_E):
            self.cur.execute("DELETE FROM LICHHOC WHERE MaLop = %s", (lop,))
        self.cur.execute("DELETE FROM LOPHOCPHAN WHERE MaLop LIKE 'TLICH.%'")

    def them(self, lop, phong, thu, tiet, so_tiet):
        self.cur.execute("INSERT INTO LICHHOC (MaLop, MaPhong, Thu, TietBatDau, SoTiet) VALUES (%s,%s,%s,%s,%s)",
                         (lop, phong, thu, tiet, so_tiet))
        return self.cur.lastrowid

    def assert_bi_chan(self, ham, mau):
        with self.assertRaises(pymysql.MySQLError) as ctx:
            ham()
        self.assertIn(mau, str(ctx.exception))

    # ---- INSERT: ca đúng ----------------------------------------------------
    def test_lich_hop_le(self):
        self.them(LOP_A, "A101", 4, 5, 2)          # thứ 4, không ai dùng A101 lúc đó (GV03 cũng rảnh)

    def test_tiet_ke_nhau_khong_trung(self):
        # INT101.01: A101 thứ 2 tiết 1-3. Lịch mới thứ 2 tiết 4-6 chỉ "kề" chứ không giao nhau.
        self.them(LOP_A, "A101", 2, 4, 3)

    def test_khac_hoc_ky_cung_phong_cung_gio_van_duoc(self):
        # Cùng phòng A101, cùng thứ 2 tiết 1-3 với INT101.2026-1.01 nhưng LOP_C thuộc học kỳ 2026-2
        self.them(LOP_C, "A101", 2, 1, 3)

    # ---- INSERT: ca bị chặn -------------------------------------------------
    def test_trung_phong(self):
        # A101 thứ 2 tiết 2-4 giao với INT101.2026-1.01 (tiết 1-3); GV03 rảnh thứ 2 -> chỉ trùng phòng
        self.assert_bi_chan(lambda: self.them(LOP_A, "A101", 2, 2, 3), "Trùng phòng A101")

    def test_trung_giang_vien(self):
        # GV03 đã dạy ECO101.2026-1.01 thứ 5 tiết 1-3. Xếp LOP_A thứ 5 tiết 2-4 ở A102 (rảnh) -> chỉ trùng GV
        self.assert_bi_chan(lambda: self.them(LOP_A, "A102", 5, 2, 3), "Trùng lịch giảng viên GV03")

    def test_hai_lich_cua_chinh_mot_lop_giao_nhau(self):
        self.them(LOP_A, "A101", 4, 1, 3)
        # phòng B201 rảnh thứ 4, nhưng GV03 đã có buổi thứ 4 tiết 1-3 của chính lớp này
        self.assert_bi_chan(lambda: self.them(LOP_A, "B201", 4, 3, 2), "Trùng lịch giảng viên GV03")

    def test_phong_nho_hon_si_so(self):
        # LOP_B sĩ số tối đa 100 > sức chứa A101 (60)
        self.assert_bi_chan(lambda: self.them(LOP_B, "A101", 7, 1, 3), "nhỏ hơn sĩ số tối đa")

    def test_lop_khong_ton_tai_nhuong_cho_khoa_ngoai(self):
        with self.assertRaises(pymysql.MySQLError) as ctx:
            self.them("KHONG.TON.TAI", "A101", 4, 1, 3)
        self.assertEqual(ctx.exception.args[0], 1452)      # lỗi khóa ngoại chuẩn, không phải thông báo của trigger

    def test_phong_khong_ton_tai_nhuong_cho_khoa_ngoai(self):
        with self.assertRaises(pymysql.MySQLError) as ctx:
            self.them(LOP_A, "ZZZ", 4, 1, 3)
        self.assertEqual(ctx.exception.args[0], 1452)

    # ---- UPDATE -------------------------------------------------------------
    def test_sua_thanh_trung_phong_bi_chan(self):
        ma = self.them(LOP_A, "A101", 4, 1, 3)
        self.assert_bi_chan(lambda: self.cur.execute("UPDATE LICHHOC SET Thu = 2, TietBatDau = 2 WHERE MaLich = %s", (ma,)),
                            "Trùng phòng A101")

    def test_sua_thanh_trung_giang_vien_bi_chan(self):
        ma = self.them(LOP_A, "A101", 4, 1, 3)       # hợp lệ
        # đổi sang thứ 5 tiết 2-4: A101 rảnh nhưng GV03 đang dạy ECO101.2026-1.01 (thứ 5 tiết 1-3)
        self.assert_bi_chan(lambda: self.cur.execute("UPDATE LICHHOC SET Thu = 5, TietBatDau = 2 WHERE MaLich = %s", (ma,)),
                            "Trùng lịch giảng viên")

    def test_sua_doi_phong_sang_phong_trung_bi_chan(self):
        ma = self.them(LOP_A, "A102", 2, 1, 3)       # thứ 2 tiết 1-3 ở A102: hợp lệ
        self.assert_bi_chan(lambda: self.cur.execute("UPDATE LICHHOC SET MaPhong = 'A101' WHERE MaLich = %s", (ma,)),
                            "Trùng phòng A101")

    def test_sua_khong_tu_trung_voi_chinh_minh(self):
        # Kéo dài buổi học của chính nó (khoảng mới giao với khoảng cũ của nó) vẫn phải được
        ma = self.them(LOP_A, "A101", 4, 1, 3)
        self.cur.execute("UPDATE LICHHOC SET SoTiet = 4 WHERE MaLich = %s", (ma,))
        self.cur.execute("SELECT SoTiet FROM LICHHOC WHERE MaLich = %s", (ma,))
        self.assertEqual(self.cur.fetchone()[0], 4)

    def test_that_bai_khong_de_lai_dau_vet(self):
        self.assert_bi_chan(lambda: self.them(LOP_A, "A101", 2, 2, 3), "Trùng phòng")
        self.cur.execute("SELECT COUNT(*) FROM LICHHOC WHERE MaLop = %s", (LOP_A,))
        self.assertEqual(self.cur.fetchone()[0], 0)

    # ---- Đồng thời ----------------------------------------------------------
    def chay_song_song(self, cac_lich):
        """cac_lich: list[(lop, phong, thu, tiet, so_tiet)] - mỗi lịch một kết nối + một luồng, xuất phát cùng lúc.
        Trả list kết quả: "ok" hoặc chuỗi lỗi."""
        ket_qua = [None] * len(cac_lich)
        barrier = threading.Barrier(len(cac_lich))

        def worker(i, lich):
            conn = connect()
            try:
                cur = conn.cursor()
                barrier.wait()
                try:
                    cur.execute("INSERT INTO LICHHOC (MaLop, MaPhong, Thu, TietBatDau, SoTiet) VALUES (%s,%s,%s,%s,%s)", lich)
                    ket_qua[i] = "ok"
                except pymysql.MySQLError as e:
                    ket_qua[i] = str(e)
            finally:
                conn.close()

        ths = [threading.Thread(target=worker, args=(i, lich)) for i, lich in enumerate(cac_lich)]
        [t.start() for t in ths]
        [t.join() for t in ths]
        return ket_qua

    def test_hai_nguoi_cung_phong_cung_gio_chi_mot_thanh_cong(self):
        """LOP_A (GV03) và LOP_D (GV02) cùng xếp vào phòng B201 thứ 2 tiết 1-3: chỉ có thể va chạm về PHÒNG."""
        kq = self.chay_song_song([(LOP_A, "B201", 2, 1, 3), (LOP_D, "B201", 2, 1, 3)])
        self.assertEqual(kq.count("ok"), 1, kq)
        self.assertTrue(all("Trùng phòng B201" in k for k in kq if k != "ok"), kq)

    def test_hai_nguoi_cung_giang_vien_cung_gio_chi_mot_thanh_cong(self):
        """LOP_A và LOP_E (cùng GV03) xếp vào hai phòng KHÁC nhau (A101, B201) cùng thứ 6 tiết 5-7: chỉ va chạm về GIẢNG VIÊN."""
        kq = self.chay_song_song([(LOP_A, "A101", 6, 5, 3), (LOP_E, "B201", 6, 5, 3)])
        self.assertEqual(kq.count("ok"), 1, kq)
        self.assertTrue(all("Trùng lịch giảng viên GV03" in k for k in kq if k != "ok"), kq)


if __name__ == "__main__":
    unittest.main(verbosity=2)
