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
DROP TRIGGER IF EXISTS trg_KiemTraLichPhongGV_Insert;
DROP TRIGGER IF EXISTS trg_KiemTraLichPhongGV_Update;
DROP PROCEDURE IF EXISTS sp_KiemTraLichHoc;
DROP TRIGGER IF EXISTS trg_TinhDiemTongKet_Insert;
DROP TRIGGER IF EXISTS trg_TinhDiemTongKet_Update;
DROP FUNCTION IF EXISTS fn_TinhDiemTongKet;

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
-- LICHHOC: chặn trùng PHÒNG, trùng GIẢNG VIÊN, phòng quá nhỏ.  (TV2)
-- Logic viết MỘT lần trong sp_KiemTraLichHoc; hai trigger _Insert/_Update chỉ việc CALL nó.
--   p_MaLich: 0 khi INSERT; = OLD.MaLich khi UPDATE (để loại chính dòng đang sửa).
-- Khóa: hai người cùng xếp MỘT phòng (hoặc MỘT giảng viên) vào cùng giờ phải xếp hàng, nếu không cả hai
--   cùng thấy "chưa trùng" rồi cùng ghi. Thứ tự khóa cố định: PHONGHOC -> LOPHOCPHAN -> GIANGVIEN.
--   !! Mọi lệnh khóa (FOR UPDATE / LOCK IN SHARE MODE) phải đứng TRƯỚC mọi SELECT thường: InnoDB mặc định
--   REPEATABLE READ tạo "ảnh chụp" dữ liệu ở lần đọc thường đầu tiên; đọc thường trước khi chờ được khóa
--   thì sau khi được khóa vẫn thấy dữ liệu cũ (người kia đã COMMIT mà mình không thấy). Ai gọi INSERT/UPDATE
--   LICHHOC trong một transaction dài (vd sp_ThemLichHoc của TV3) cũng nên khóa trước khi đọc thường.
-- ---------------------------------------------------------------------
DELIMITER $$

CREATE PROCEDURE sp_KiemTraLichHoc(
  IN p_MaLich  INT,
  IN p_MaLop   VARCHAR(20),
  IN p_MaPhong VARCHAR(10),
  IN p_Thu     TINYINT,
  IN p_Tiet    TINYINT,
  IN p_SoTiet  TINYINT
)
main: BEGIN
  DECLARE v_MaHK      VARCHAR(10);
  DECLARE v_MaGV      VARCHAR(10);
  DECLARE v_SiSoToiDa SMALLINT;
  DECLARE v_SucChua   SMALLINT;
  DECLARE v_Lop       VARCHAR(20);
  DECLARE v_Msg       VARCHAR(128);

  -- 1) KHÓA TRƯỚC: phòng -> lớp -> giảng viên. Đối tượng không tồn tại thì bỏ qua,
  --    để khóa ngoại của LICHHOC báo lỗi chuẩn (mã 1452).
  SELECT SucChua INTO v_SucChua FROM PHONGHOC WHERE MaPhong = p_MaPhong FOR UPDATE;
  IF v_SucChua IS NULL THEN
    LEAVE main;
  END IF;

  -- Khóa chia sẻ (không chặn các lớp khác, chỉ giữ cho dòng lớp không bị đổi giữa chừng)
  SELECT MaHK, MaGV, SiSoToiDa INTO v_MaHK, v_MaGV, v_SiSoToiDa
    FROM LOPHOCPHAN WHERE MaLop = p_MaLop LOCK IN SHARE MODE;
  IF v_MaHK IS NULL THEN
    LEAVE main;
  END IF;

  SELECT MaGV INTO v_MaGV FROM GIANGVIEN WHERE MaGV = v_MaGV FOR UPDATE;

  -- 2) Từ đây mới kiểm tra bằng SELECT thường.
  -- (c) Phòng phải đủ chỗ cho sĩ số tối đa của lớp
  IF v_SucChua < v_SiSoToiDa THEN
    SET v_Msg = CONCAT('Phòng ', p_MaPhong, ' chỉ chứa ', v_SucChua, ' chỗ, nhỏ hơn sĩ số tối đa ', v_SiSoToiDa);
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_Msg;
  END IF;

  -- (a) Trùng PHÒNG: cùng phòng, cùng học kỳ, cùng thứ, tiết giao nhau (khác dòng đang xét)
  --     Giao nhau: a.Tiet < b.Tiet + b.SoTiet AND b.Tiet < a.Tiet + a.SoTiet (như fn_TrungLich)
  SET v_Lop = NULL;
  SELECT lh.MaLop INTO v_Lop
    FROM LICHHOC lh
    JOIN LOPHOCPHAN l ON l.MaLop = lh.MaLop
   WHERE lh.MaPhong = p_MaPhong
     AND l.MaHK     = v_MaHK
     AND lh.Thu     = p_Thu
     AND lh.MaLich <> p_MaLich
     AND p_Tiet < lh.TietBatDau + lh.SoTiet
     AND lh.TietBatDau < p_Tiet + p_SoTiet
   LIMIT 1;
  IF v_Lop IS NOT NULL THEN
    SET v_Msg = CONCAT('Trùng phòng ', p_MaPhong, ' với lớp ', v_Lop);
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_Msg;
  END IF;

  -- (b) Trùng GIẢNG VIÊN: cùng giảng viên (lấy từ LOPHOCPHAN), cùng học kỳ, cùng thứ, tiết giao nhau
  SET v_Lop = NULL;
  SELECT lh.MaLop INTO v_Lop
    FROM LICHHOC lh
    JOIN LOPHOCPHAN l ON l.MaLop = lh.MaLop
   WHERE l.MaGV   = v_MaGV
     AND l.MaHK   = v_MaHK
     AND lh.Thu   = p_Thu
     AND lh.MaLich <> p_MaLich
     AND p_Tiet < lh.TietBatDau + lh.SoTiet
     AND lh.TietBatDau < p_Tiet + p_SoTiet
   LIMIT 1;
  IF v_Lop IS NOT NULL THEN
    SET v_Msg = CONCAT('Trùng lịch giảng viên ', v_MaGV, ' với lớp ', v_Lop);
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_Msg;
  END IF;
END$$

CREATE TRIGGER trg_KiemTraLichPhongGV_Insert
BEFORE INSERT ON LICHHOC
FOR EACH ROW
BEGIN
  CALL sp_KiemTraLichHoc(0, NEW.MaLop, NEW.MaPhong, NEW.Thu, NEW.TietBatDau, NEW.SoTiet);
END$$

CREATE TRIGGER trg_KiemTraLichPhongGV_Update
BEFORE UPDATE ON LICHHOC
FOR EACH ROW
BEGIN
  CALL sp_KiemTraLichHoc(OLD.MaLich, NEW.MaLop, NEW.MaPhong, NEW.Thu, NEW.TietBatDau, NEW.SoTiet);
END$$

DELIMITER ;

-- ---------------------------------------------------------------------
-- DIEM: tự tính DiemTongKet = TyLe*QuaTrinh + (1-TyLe)*Thi, làm tròn 2 chữ số.  (TV2)
--   TyLe = MONHOC.TyLeQuaTrinh của môn (đi từ DIEM.MaLop -> LOPHOCPHAN -> MONHOC).
--   Chưa đủ cả hai điểm -> DiemTongKet = NULL (môn chưa kết thúc, fn_TinhGPA bỏ qua).
--   Người nhập KHÔNG được tự đặt DiemTongKet: trigger luôn ghi đè giá trị trong NEW.
--   Logic nằm trong fn_TinhDiemTongKet (viết một lần); hai trigger _Insert/_Update chỉ gọi hàm này.
--   Điểm ngoài 0..10 bị chặn với thông báo tiếng Việt (CHECK ở schema là chốt chặn cuối).
--   Lưu ý: sửa TyLeQuaTrinh của một môn KHÔNG tự tính lại điểm đã nhập trước đó.
-- ---------------------------------------------------------------------
DELIMITER $$

CREATE FUNCTION fn_TinhDiemTongKet(p_MaLop VARCHAR(20), p_QT DECIMAL(4,2), p_Thi DECIMAL(4,2))
RETURNS DECIMAL(4,2)
READS SQL DATA
BEGIN
  DECLARE v_TyLe DECIMAL(3,2);

  IF p_QT IS NOT NULL AND (p_QT < 0 OR p_QT > 10) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Điểm quá trình phải nằm trong khoảng 0 đến 10';
  END IF;
  IF p_Thi IS NOT NULL AND (p_Thi < 0 OR p_Thi > 10) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Điểm thi phải nằm trong khoảng 0 đến 10';
  END IF;

  IF p_QT IS NULL OR p_Thi IS NULL THEN
    RETURN NULL;
  END IF;

  SELECT m.TyLeQuaTrinh INTO v_TyLe
    FROM LOPHOCPHAN l
    JOIN MONHOC m ON m.MaMon = l.MaMon
   WHERE l.MaLop = p_MaLop;
  IF v_TyLe IS NULL THEN
    RETURN NULL;                      -- lớp không tồn tại: để khóa ngoại của DIEM báo lỗi chuẩn
  END IF;

  RETURN ROUND(v_TyLe * p_QT + (1 - v_TyLe) * p_Thi, 2);
END$$

CREATE TRIGGER trg_TinhDiemTongKet_Insert
BEFORE INSERT ON DIEM
FOR EACH ROW
BEGIN
  SET NEW.DiemTongKet = fn_TinhDiemTongKet(NEW.MaLop, NEW.DiemQuaTrinh, NEW.DiemThi);
END$$

CREATE TRIGGER trg_TinhDiemTongKet_Update
BEFORE UPDATE ON DIEM
FOR EACH ROW
BEGIN
  SET NEW.DiemTongKet = fn_TinhDiemTongKet(NEW.MaLop, NEW.DiemQuaTrinh, NEW.DiemThi);
END$$

DELIMITER ;
