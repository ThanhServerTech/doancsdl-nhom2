"""Kiểm thử sao lưu/phục hồi (TV2): database/backup_restore/backup_restore.py.

Nguồn là DB thật `dkhp` (chỉ ĐỌC khi sao lưu); mọi thao tác phục hồi đều vào DB thử `dkhp_brtest`
và thư mục tạm, nên không đụng vào dữ liệu thật.
"""
import contextlib
import importlib.util
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import pymysql

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from config.env import db_config  # noqa: E402

_spec = importlib.util.spec_from_file_location("backup_restore", ROOT / "database" / "backup_restore" / "backup_restore.py")
br = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(br)

DB_THU = "dkhp_brtest"


def chay(*argv):
    """Gọi main() như dòng lệnh; trả (mã thoát, nội dung in ra). SystemExit từ loi() được chuyển thành mã thoát."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        try:
            ma = br.main(list(argv))
        except SystemExit as e:
            ma = e.code
    return ma, out.getvalue()


class TestBackupRestore(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            br.tim_cong_cu("mysqldump")
            br.tim_cong_cu("mysql")
        except SystemExit:
            raise unittest.SkipTest("máy không có mysqldump/mysql trong PATH")

    def setUp(self):
        self.thu_muc = tempfile.mkdtemp(prefix="dkhp_bk_")
        self.cfg = db_config()
        self.conn = pymysql.connect(**{k: self.cfg[k] for k in ("host", "port", "user", "password")},
                                    charset="utf8mb4", autocommit=True)
        self.cur = self.conn.cursor()
        self.cur.execute(f"DROP DATABASE IF EXISTS {DB_THU}")
        # giá trị lấy từ DB thật để test không hỏng khi dữ liệu mẫu thay đổi
        self.cur.execute(f"SELECT COUNT(*) FROM {self.cfg['database']}.SINHVIEN")
        self.so_sv = self.cur.fetchone()[0]
        self.cur.execute(f"SELECT MaSV, HoTen FROM {self.cfg['database']}.SINHVIEN ORDER BY MaSV LIMIT 1")
        self.ma_sv, self.ten_sv = self.cur.fetchone()

    def tearDown(self):
        self.cur.execute(f"DROP DATABASE IF EXISTS {DB_THU}")
        self.conn.close()
        shutil.rmtree(self.thu_muc, ignore_errors=True)

    def sao_luu(self):
        ma, out = chay("backup", "--thu-muc", self.thu_muc)
        self.assertEqual(ma, 0, out)
        ds = sorted(Path(self.thu_muc).glob("*.sql"))
        self.assertEqual(len(ds), 1)
        return ds[0]

    def phuc_hoi(self, file_sql):
        return chay("restore", str(file_sql), "--thu-muc", self.thu_muc, "--db-dich", DB_THU, "--yes")

    def doc(self, sql):
        self.cur.execute(sql)
        return self.cur.fetchall()

    # ---- nội dung file sao lưu ----------------------------------------------
    def test_file_sao_luu_co_thu_tuc_trigger_va_tieng_viet(self):
        f = self.sao_luu()
        text = f.read_text(encoding="utf-8")
        self.assertIn("CREATE", text)
        for ten in ("sp_DangKyHocPhan", "fn_TinhGPA", "trg_KiemTraSiSo", "trg_TinhDiemTongKet_Insert",
                    "trg_KiemTraLichPhongGV_Insert"):
            self.assertIn(ten, text, f"bản sao lưu thiếu {ten} (quên --routines/--triggers?)")
        self.assertIn(self.ten_sv, text)                            # tên có dấu còn nguyên, không thành ???
        self.assertNotIn("\ufffd", text)

    def test_dau_van_tay_nam_o_cuoi_file_va_doc_duoc(self):
        f = self.sao_luu()
        dvt = br.doc_dau_van_tay(f)
        self.assertEqual(set(dvt["bang"]) >= {"SINHVIEN", "DANGKY", "DIEM", "LOPHOCPHAN"}, True)
        self.assertGreaterEqual(len(dvt["triggers"]), 9)
        self.assertGreaterEqual(len(dvt["routines"]), 10)
        json.dumps(dvt)                                             # tuần tự hóa được

    # ---- phục hồi -----------------------------------------------------------
    def test_phuc_hoi_khop_hoan_toan(self):
        f = self.sao_luu()
        ma, out = self.phuc_hoi(f)
        self.assertEqual(ma, 0, out)
        self.assertIn("KẾT LUẬN: KHỚP", out)
        goc = br.chup_dau_van_tay(self.cfg, self.cfg["database"])
        moi = br.chup_dau_van_tay(self.cfg, DB_THU)
        self.assertEqual(br.so_sanh(goc, moi), [])

    def test_sau_phuc_hoi_ham_va_trigger_van_chay(self):
        self.phuc_hoi(self.sao_luu())
        self.cur.execute(f"SELECT {self.cfg['database']}.fn_TinhGPA('{self.ma_sv}')")
        goc = self.cur.fetchone()[0]
        self.cur.execute(f"SELECT {DB_THU}.fn_TinhGPA('{self.ma_sv}')")
        self.assertEqual(self.cur.fetchone()[0], goc)
        # trigger chặn trùng phòng phải còn hiệu lực trong DB phục hồi (A101 thứ 2 tiết 2-4 đụng INT101.2026-1.01)
        with self.assertRaises(pymysql.MySQLError) as ctx:
            self.cur.execute(f"INSERT INTO {DB_THU}.LICHHOC (MaLop, MaPhong, Thu, TietBatDau, SoTiet) "
                             "VALUES ('ECO101.2026-1.02', 'A101', 2, 2, 3)")
        self.assertIn("Trùng phòng", str(ctx.exception))

    def test_phuc_hoi_de_len_database_da_co(self):
        f = self.sao_luu()
        self.phuc_hoi(f)
        self.cur.execute(f"DROP TABLE {DB_THU}.DIEM")                  # phá DB thử
        self.cur.execute(f"DROP TABLE {DB_THU}.DANGKY")
        ma, out = self.phuc_hoi(f)                                  # phục hồi lần nữa phải đưa về đúng
        self.assertEqual(ma, 0, out)
        self.assertIn("KẾT LUẬN: KHỚP", out)

    # ---- đối chiếu phát hiện sai lệch ---------------------------------------
    def test_phat_hien_sua_noi_dung_khi_so_dong_khong_doi(self):
        f = self.sao_luu()
        self.phuc_hoi(f)
        self.cur.execute(f"UPDATE {DB_THU}.SINHVIEN SET HoTen = CONCAT(HoTen, 'x') WHERE MaSV = '{self.ma_sv}'")
        ma, out = chay("verify", str(f), "--thu-muc", self.thu_muc, "--db-dich", DB_THU)
        self.assertEqual(ma, 1)
        self.assertIn("NỘI DUNG khác", out)

    def test_phat_hien_mat_dong_va_mat_trigger(self):
        f = self.sao_luu()
        self.phuc_hoi(f)
        self.cur.execute("SET foreign_key_checks = 0")
        self.cur.execute(f"DELETE FROM {DB_THU}.DIEM LIMIT 1")
        self.cur.execute(f"DROP TRIGGER {DB_THU}.trg_KiemTraSiSo")
        ma, out = chay("verify", str(f), "--thu-muc", self.thu_muc, "--db-dich", DB_THU)
        self.assertEqual(ma, 1)
        self.assertIn("bảng DIEM: số dòng", out)
        self.assertIn("thiếu trigger: trg_KiemTraSiSo", out)

    # ---- an toàn --------------------------------------------------------------
    def test_khong_xac_nhan_thi_khong_xoa_gi(self):
        f = self.sao_luu()
        self.phuc_hoi(f)
        with mock.patch("sys.stdin") as stdin:
            stdin.isatty.return_value = False                      # chạy không có người ngồi trả lời
            ma, out = chay("restore", str(f), "--thu-muc", self.thu_muc, "--db-dich", DB_THU)
        self.assertNotEqual(ma, 0)
        self.assertEqual(self.doc(f"SELECT COUNT(*) FROM {DB_THU}.SINHVIEN")[0][0], self.so_sv)   # DB thử còn nguyên

    def test_go_sai_xac_nhan_thi_huy(self):
        f = self.sao_luu()
        self.phuc_hoi(f)
        with mock.patch("sys.stdin") as stdin, mock.patch("builtins.input", return_value="co"):
            stdin.isatty.return_value = True
            ma, out = chay("restore", str(f), "--thu-muc", self.thu_muc, "--db-dich", DB_THU)
        self.assertEqual(ma, 2)
        self.assertEqual(self.doc(f"SELECT COUNT(*) FROM {DB_THU}.SINHVIEN")[0][0], self.so_sv)

    def test_phuc_hoi_khi_chua_co_ban_sao_luu_bao_loi_ro_rang(self):
        ma, out = chay("restore", "--thu-muc", self.thu_muc, "--db-dich", DB_THU, "--yes")
        self.assertNotEqual(ma, 0)
        self.assertIn("không tìm thấy bản sao lưu", out)

    def test_file_khong_co_dau_van_tay_van_nap_duoc(self):
        f = self.sao_luu()
        text = f.read_text(encoding="utf-8")
        f.write_text("\n".join(l for l in text.splitlines() if not l.startswith(br.DONG_DAU_VAN_TAY)) + "\n", encoding="utf-8")
        ma, out = self.phuc_hoi(f)
        self.assertEqual(ma, 0, out)
        self.assertEqual(self.doc(f"SELECT COUNT(*) FROM {DB_THU}.SINHVIEN")[0][0], self.so_sv)


    # ---- GTID (MySQL 8 bật GTID: lỗi 3546 khi nạp lại vào chính máy chủ) -------
    def test_chon_tuy_chon_gtid_theo_loai_mysqldump(self):
        with mock.patch.object(br.subprocess, "run") as run:
            run.return_value.stdout = "mysqldump  Ver 8.0.36 for Win64 on x86_64 (MySQL Community Server - GPL)"
            self.assertEqual(br.tuy_chon_gtid("mysqldump"), ["--set-gtid-purged=OFF"])
            run.return_value.stdout = "mysqldump  Ver 10.19 Distrib 10.11.14-MariaDB, for debian-linux-gnu (x86_64)"
            self.assertEqual(br.tuy_chon_gtid("mysqldump"), [])

    def test_bo_loc_gtid_purged_mot_dong_va_nhieu_dong(self):
        f = Path(self.thu_muc) / "x.sql"
        f.write_bytes(
            b"SELECT 1;\n"
            b"SET @@GLOBAL.GTID_PURGED=/*!80000 '+'*/ 'aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee:1-45';\n"
            b"SELECT 2;\n"
            b"SET @@GLOBAL.GTID_PURGED=/*!80000 '+'*/ 'aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee:1-45,\n"
            b"ffffffff-bbbb-cccc-dddd-eeeeeeeeeeee:1-7';\n"
            b"SELECT 3;\n"
            b"-- SET @@GLOBAL.GTID_PURGED trong chu thich van giu\n")
        con_lai = b"".join(br.doc_bo_gtid_purged(f)).decode()
        self.assertEqual(con_lai.splitlines()[:3], ["SELECT 1;", "SELECT 2;", "SELECT 3;"])
        self.assertNotIn("ffffffff", con_lai)

    def test_phuc_hoi_file_co_dong_gtid_purged_van_thanh_cong(self):
        """File tạo bởi mysqldump mặc định trên MySQL 8 có dòng GTID_PURGED; phải nạp được mà không lỗi 3546."""
        f = self.sao_luu()
        dong = f.read_bytes().splitlines(keepends=True)
        dong.insert(20, b"SET @@GLOBAL.GTID_PURGED=/*!80000 '+'*/ 'aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee:1-45';\n")
        f.write_bytes(b"".join(dong))
        ma, out = self.phuc_hoi(f)
        self.assertEqual(ma, 0, out)
        self.assertIn("KẾT LUẬN: KHỚP", out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
