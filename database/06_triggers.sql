-- =====================================================================
-- 06_triggers.sql                                 Người phụ trách: TV2
-- TV1 đã viết BẢN MẪU 3 trigger trên DANGKY (đường găng của sp_DangKyHocPhan).
-- TV2: review, hoàn thiện và viết phần còn lại (TODO ở cuối file).
--
-- !! MySQL KHÔNG cho một trigger gắn nhiều sự kiện (không có "AFTER INSERT OR DELETE").
--    Đề cương ghi "INSERT/DELETE" nghĩa là phải viết 2 trigger riêng: *_Insert và *_Delete.
-- !! Trigger không được UPDATE chính bảng mà nó gắn vào; chỉ sửa bảng khác (ở đây là LOPHOCPHAN).
-- !! Lỗi 1419 khi tạo trigger = server bật binary log: chạy bằng tài khoản root, hoặc
--    SET GLOBAL log_bin_trust_function_creators = 1;
-- =====================================================================
USE dkhp;

DROP TRIGGER IF EXISTS trg_KiemTraSiSo;
DROP TRIGGER IF EXISTS trg_CapNhatSiSo_Insert;
DROP TRIGGER IF EXISTS trg_CapNhatSiSo_Delete;
DROP TRIGGER IF EXISTS trg_KiemTraTaiKhoan_Insert;
DROP TRIGGER IF EXISTS trg_KiemTraTaiKhoan_Update;

DELIMITER $$

-- Chặn đăng ký khi lớp đầy hoặc ngoài thời gian đăng ký. Có tác dụng cả khi chèn thẳng bằng SQL.
CREATE TRIGGER trg_KiemTraSiSo
BEFORE INSERT ON DANGKY
FOR EACH ROW
BEGIN
  DECLARE v_Max     SMALLINT;
  DECLARE v_HienTai SMALLINT;
  DECLARE v_BatDau  DATETIME;
  DECLARE v_KetThuc DATETIME;

  -- FOR UPDATE: chèn thẳng bằng SQL cũng phải xếp hàng, không đọc phải sĩ số cũ
  SELECT l.SiSoToiDa, l.SiSoHienTai, h.NgayBatDauDK, h.NgayKetThucDK
    INTO v_Max, v_HienTai, v_BatDau, v_KetThuc
    FROM LOPHOCPHAN l
    JOIN HOCKY h ON h.MaHK = l.MaHK
   WHERE l.MaLop = NEW.MaLop
     FOR UPDATE;

  IF NOW() < v_BatDau OR NOW() > v_KetThuc THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Ngoài thời gian đăng ký của học kỳ';
  END IF;
  IF v_HienTai >= v_Max THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Lớp đã đầy';
  END IF;
END$$

CREATE TRIGGER trg_CapNhatSiSo_Insert
AFTER INSERT ON DANGKY
FOR EACH ROW
BEGIN
  UPDATE LOPHOCPHAN SET SiSoHienTai = SiSoHienTai + 1 WHERE MaLop = NEW.MaLop;
END$$

CREATE TRIGGER trg_CapNhatSiSo_Delete
AFTER DELETE ON DANGKY
FOR EACH ROW
BEGIN
  UPDATE LOPHOCPHAN SET SiSoHienTai = SiSoHienTai - 1 WHERE MaLop = OLD.MaLop;
END$$

-- TAIKHOAN: mỗi tài khoản gắn với đúng một sinh viên HOẶC một giảng viên HOẶC không ai (admin),
-- khớp với VaiTro. (Bản mẫu TV1; TV2 review.)
CREATE TRIGGER trg_KiemTraTaiKhoan_Insert
BEFORE INSERT ON TAIKHOAN
FOR EACH ROW
BEGIN
  IF NOT ( (NEW.VaiTro = 'SINHVIEN'  AND NEW.MaSV IS NOT NULL AND NEW.MaGV IS NULL)
        OR (NEW.VaiTro = 'GIANGVIEN' AND NEW.MaGV IS NOT NULL AND NEW.MaSV IS NULL)
        OR (NEW.VaiTro = 'ADMIN'     AND NEW.MaSV IS NULL     AND NEW.MaGV IS NULL) ) THEN
    SIGNAL SQLSTATE '45000'
      SET MESSAGE_TEXT = 'Vai trò và MaSV/MaGV không khớp (chỉ một trong hai, admin thì để trống cả hai)';
  END IF;
END$$

CREATE TRIGGER trg_KiemTraTaiKhoan_Update
BEFORE UPDATE ON TAIKHOAN
FOR EACH ROW
BEGIN
  IF NOT ( (NEW.VaiTro = 'SINHVIEN'  AND NEW.MaSV IS NOT NULL AND NEW.MaGV IS NULL)
        OR (NEW.VaiTro = 'GIANGVIEN' AND NEW.MaGV IS NOT NULL AND NEW.MaSV IS NULL)
        OR (NEW.VaiTro = 'ADMIN'     AND NEW.MaSV IS NULL     AND NEW.MaGV IS NULL) ) THEN
    SIGNAL SQLSTATE '45000'
      SET MESSAGE_TEXT = 'Vai trò và MaSV/MaGV không khớp (chỉ một trong hai, admin thì để trống cả hai)';
  END IF;
END$$

DELIMITER ;

-- ---------------------------------------------------------------------
-- TODO(TV2): trg_KiemTraLichPhongGV_Insert / trg_KiemTraLichPhongGV_Update   (BEFORE, trên LICHHOC)
--   Chặn (SIGNAL 45000, thông báo rõ) khi lịch mới/đã sửa:
--     (a) trùng PHÒNG: cùng MaPhong, cùng Thu, tiết giao nhau, và hai lớp CÙNG HỌC KỲ
--         (LICHHOC không có MaHK -> JOIN qua LOPHOCPHAN).
--     (b) trùng GIẢNG VIÊN: cùng MaGV (lấy từ LOPHOCPHAN), cùng Thu, tiết giao nhau, cùng học kỳ.
--     (c) (mở rộng) SucChua của phòng < SiSoToiDa của lớp.
--   Khi UPDATE nhớ loại chính dòng đang sửa: AND MaLich <> NEW.MaLich.
--   Điều kiện giao nhau (copy từ fn_TrungLich): a.Tiet < b.Tiet + b.SoTiet AND b.Tiet < a.Tiet + a.SoTiet
--   Mẹo: viết logic 1 lần trong 1 procedure phụ rồi cho cả 2 trigger CALL nó.
--
-- TODO(TV2): trg_TinhDiemTongKet_Insert / trg_TinhDiemTongKet_Update          (BEFORE, trên DIEM)
--   - Báo lỗi nếu DiemQuaTrinh/DiemThi nằm ngoài 0..10 (CHECK ở schema là chốt chặn cuối,
--     trigger cho thông báo tiếng Việt dễ hiểu).
--   - Nếu cả hai điểm đã có: SET NEW.DiemTongKet = ROUND(TyLe*NEW.DiemQuaTrinh + (1-TyLe)*NEW.DiemThi, 2)
--     với TyLe = MONHOC.TyLeQuaTrinh của môn (JOIN LOPHOCPHAN theo NEW.MaLop); ngược lại = NULL.
--   - Người nhập không được tự đặt DiemTongKet: luôn ghi đè giá trị trong NEW.
--
-- ---------------------------------------------------------------------
