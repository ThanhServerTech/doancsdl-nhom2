-- =====================================================================
-- 05_procedures_crud.sql                          Người phụ trách: TV3 (TV1 viết sẵn 3 SP mẫu)
-- Thủ tục thêm/sửa/xóa cho danh mục + nhập điểm.
--
-- TV1 đã viết xong 3 SP MẪU cho bảng SINHVIEN: sp_ThemSinhVien, sp_SuaSinhVien, sp_XoaSinhVien.
-- TV3: ĐỌC KỸ rồi nhân ra theo đúng khuôn cho các bảng còn lại (đặt tên đúng để
-- scripts/check_progress.py nhận ra):
--   sp_ThemMonHoc    sp_SuaMonHoc    sp_XoaMonHoc
--   sp_ThemLopHocPhan sp_SuaLopHocPhan sp_XoaLopHocPhan
--   sp_ThemLichHoc   sp_SuaLichHoc   sp_XoaLichHoc
--   sp_NhapDiem
--
-- KHUÔN CỦA MỘT SP (6 ý - bản mẫu bên dưới làm đúng cả 6):
--   1. Tham số cuối là OUT p_KetQua TINYINT (1 = thành công, 0 = thất bại), OUT p_ThongBao VARCHAR(255).
--   2. Chuẩn hóa đầu vào: TRIM; chuỗi rỗng của cột tùy chọn coi là NULL.
--   3. Kiểm tra những gì không cần đọc CSDL (rỗng, sai giá trị, ngày tương lai) TRƯỚC START TRANSACTION.
--   4. START TRANSACTION -> khóa dòng đối tượng đang sửa/xóa bằng SELECT ... FOR UPDATE ->
--      kiểm tra từng quy tắc bằng IF + SIGNAL (mỗi quy tắc một câu tiếng Việt riêng, <= 128 ký tự).
--   5. Ghi dữ liệu -> COMMIT -> SET p_KetQua = 1.
--   6. EXIT HANDLER FOR SQLEXCEPTION: ROLLBACK, p_KetQua = 0, và DỊCH lỗi của MySQL ra câu dễ hiểu
--      (1062 trùng khóa, 1451 còn dữ liệu tham chiếu, 1452 khóa ngoại không tồn tại, CHECK).
--      Câu do mình SIGNAL (mã 1644) được giữ nguyên.
--   Vì sao vừa kiểm tra bằng IF vừa có handler? IF cho câu thông báo chính xác ở lỗi thường gặp;
--   handler là lưới an toàn cho tình huống 2 người thao tác cùng lúc (cả hai cùng qua bước kiểm tra).
--   KHÔNG SELECT rồi UPDATE/DELETE mà không có START TRANSACTION.
--
-- Ràng buộc nghiệp vụ gợi ý cho từng cặp (TV3 làm):
--   - sp_XoaMonHoc        : không xóa nếu còn LOPHOCPHAN hoặc MONTIENQUYET tham chiếu.
--   - sp_SuaLopHocPhan    : SiSoToiDa mới không được nhỏ hơn SiSoHienTai (CHECK cũng chặn).
--   - sp_XoaLopHocPhan    : không xóa nếu đã có sinh viên đăng ký; xóa LICHHOC của lớp trước.
--   - sp_ThemLichHoc      : kiểm tra trùng phòng/giảng viên (trigger của TV2 cũng chặn - thử cả hai).
--   - sp_NhapDiem(p_MaGV, p_MaSV, p_MaLop, p_DiemQT, p_DiemThi, OUT..): chỉ cho nhập nếu
--       LOPHOCPHAN.MaGV = p_MaGV, và sinh viên có trong DANGKY của lớp; ghi bằng
--       INSERT ... ON DUPLICATE KEY UPDATE vào DIEM; KHÔNG ghi DiemTongKet (trigger của TV2 tính).
--
-- Lưu ý khi chạy thử: gọi bằng  CALL sp_ThemSinhVien('SV900','Tên',NULL,'Nam',NULL,2025,'CNTT',@kq,@tb);
--                              SELECT @kq, @tb;
-- Mẫu test: tests/test_crud_sinhvien.py
-- =====================================================================
USE dkhp;

DROP PROCEDURE IF EXISTS sp_ThemSinhVien;
DROP PROCEDURE IF EXISTS sp_SuaSinhVien;
DROP PROCEDURE IF EXISTS sp_XoaSinhVien;

DELIMITER $$

-- ---------------------------------------------------------------------
-- THÊM sinh viên
-- ---------------------------------------------------------------------
CREATE PROCEDURE sp_ThemSinhVien(
  IN  p_MaSV       VARCHAR(12),
  IN  p_HoTen      VARCHAR(100),
  IN  p_NgaySinh   DATE,
  IN  p_GioiTinh   VARCHAR(15),
  IN  p_Email      VARCHAR(100),
  IN  p_NamNhapHoc SMALLINT,
  IN  p_MaKhoa     VARCHAR(10),
  OUT p_KetQua     TINYINT,
  OUT p_ThongBao   VARCHAR(255)
)
BEGIN
  DECLARE v_Errno INT;
  DECLARE v_Msg   VARCHAR(255);

  -- Lưới an toàn (ý 6): mọi lỗi -> hoàn tác + trả thông báo, không ném lỗi ra ngoài.
  DECLARE EXIT HANDLER FOR SQLEXCEPTION
  BEGIN
    GET DIAGNOSTICS CONDITION 1 v_Errno = MYSQL_ERRNO, v_Msg = MESSAGE_TEXT;
    ROLLBACK;
    SET p_KetQua = 0;
    SET p_ThongBao = LEFT(CASE
        WHEN v_Errno = 1062             THEN 'Dữ liệu bị trùng: mã sinh viên hoặc email đã tồn tại'
        WHEN v_Errno = 1451             THEN 'Không xóa/sửa được: còn dữ liệu khác tham chiếu tới'
        WHEN v_Errno = 1452             THEN 'Dữ liệu tham chiếu không tồn tại (kiểm tra mã khoa)'
        WHEN v_Errno IN (3819, 4025)    THEN 'Dữ liệu vi phạm ràng buộc CHECK của bảng'
        ELSE v_Msg                      -- gồm cả câu do SIGNAL ở dưới (mã 1644)
      END, 255);
  END;

  SET p_KetQua = 0;
  SET p_ThongBao = '';

  -- (2) Chuẩn hóa đầu vào
  SET p_MaSV     = TRIM(p_MaSV);
  SET p_HoTen    = TRIM(p_HoTen);
  SET p_Email    = NULLIF(TRIM(p_Email), '');
  SET p_GioiTinh = NULLIF(TRIM(p_GioiTinh), '');

  -- (3) Kiểm tra không cần đọc CSDL
  IF p_MaSV IS NULL OR p_MaSV = '' THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Mã sinh viên không được để trống';
  END IF;
  IF p_HoTen IS NULL OR p_HoTen = '' THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Họ tên không được để trống';
  END IF;
  -- COLLATE utf8mb4_bin: so khớp chính xác hoa/thường và dấu. CHECK ở bảng SINHVIEN dùng collation
  -- không phân biệt hoa/dấu nên 'nam', 'Nu' vẫn lọt qua CHECK - SP chặn chặt hơn ở đây.
  IF p_GioiTinh IS NOT NULL AND p_GioiTinh COLLATE utf8mb4_bin NOT IN ('Nam', 'Nữ') THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Giới tính chỉ nhận đúng "Nam" hoặc "Nữ"';
  END IF;
  IF p_NgaySinh IS NOT NULL AND p_NgaySinh > CURDATE() THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Ngày sinh không được ở tương lai';
  END IF;

  -- (4) Giao dịch + kiểm tra quy tắc có đọc CSDL
  START TRANSACTION;

  IF NOT EXISTS (SELECT 1 FROM KHOA WHERE MaKhoa = p_MaKhoa) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Khoa không tồn tại';
  END IF;
  IF EXISTS (SELECT 1 FROM SINHVIEN WHERE MaSV = p_MaSV) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Mã sinh viên đã tồn tại';
  END IF;
  IF p_Email IS NOT NULL AND EXISTS (SELECT 1 FROM SINHVIEN WHERE Email = p_Email) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Email đã được sinh viên khác sử dụng';
  END IF;

  -- (5) Ghi dữ liệu
  INSERT INTO SINHVIEN (MaSV, HoTen, NgaySinh, GioiTinh, Email, NamNhapHoc, MaKhoa)
  VALUES (p_MaSV, p_HoTen, p_NgaySinh, p_GioiTinh, p_Email, p_NamNhapHoc, p_MaKhoa);

  COMMIT;
  SET p_KetQua = 1;
  SET p_ThongBao = 'Thêm sinh viên thành công';
END$$


-- ---------------------------------------------------------------------
-- SỬA sinh viên. MaSV là khóa nên KHÔNG đổi được; mọi cột còn lại được ghi đè bằng giá trị truyền vào
-- (ứng dụng phải truyền lại giá trị hiện tại cho cột không muốn đổi; truyền NULL = xóa giá trị).
-- ---------------------------------------------------------------------
CREATE PROCEDURE sp_SuaSinhVien(
  IN  p_MaSV       VARCHAR(12),
  IN  p_HoTen      VARCHAR(100),
  IN  p_NgaySinh   DATE,
  IN  p_GioiTinh   VARCHAR(15),
  IN  p_Email      VARCHAR(100),
  IN  p_NamNhapHoc SMALLINT,
  IN  p_MaKhoa     VARCHAR(10),
  OUT p_KetQua     TINYINT,
  OUT p_ThongBao   VARCHAR(255)
)
BEGIN
  DECLARE v_MaSV  VARCHAR(12);
  DECLARE v_Errno INT;
  DECLARE v_Msg   VARCHAR(255);

  DECLARE EXIT HANDLER FOR SQLEXCEPTION
  BEGIN
    GET DIAGNOSTICS CONDITION 1 v_Errno = MYSQL_ERRNO, v_Msg = MESSAGE_TEXT;
    ROLLBACK;
    SET p_KetQua = 0;
    SET p_ThongBao = LEFT(CASE
        WHEN v_Errno = 1062             THEN 'Dữ liệu bị trùng: mã sinh viên hoặc email đã tồn tại'
        WHEN v_Errno = 1451             THEN 'Không xóa/sửa được: còn dữ liệu khác tham chiếu tới'
        WHEN v_Errno = 1452             THEN 'Dữ liệu tham chiếu không tồn tại (kiểm tra mã khoa)'
        WHEN v_Errno IN (3819, 4025)    THEN 'Dữ liệu vi phạm ràng buộc CHECK của bảng'
        ELSE v_Msg
      END, 255);
  END;

  SET p_KetQua = 0;
  SET p_ThongBao = '';

  SET p_MaSV     = TRIM(p_MaSV);
  SET p_HoTen    = TRIM(p_HoTen);
  SET p_Email    = NULLIF(TRIM(p_Email), '');
  SET p_GioiTinh = NULLIF(TRIM(p_GioiTinh), '');

  IF p_HoTen IS NULL OR p_HoTen = '' THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Họ tên không được để trống';
  END IF;
  IF p_GioiTinh IS NOT NULL AND p_GioiTinh COLLATE utf8mb4_bin NOT IN ('Nam', 'Nữ') THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Giới tính chỉ nhận đúng "Nam" hoặc "Nữ"';
  END IF;
  IF p_NgaySinh IS NOT NULL AND p_NgaySinh > CURDATE() THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Ngày sinh không được ở tương lai';
  END IF;

  START TRANSACTION;

  -- Khóa dòng sinh viên đang sửa: không ai xóa/đăng ký chen vào giữa lúc ta kiểm tra và ghi.
  SELECT MaSV INTO v_MaSV FROM SINHVIEN WHERE MaSV = p_MaSV FOR UPDATE;
  IF v_MaSV IS NULL THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Sinh viên không tồn tại';
  END IF;

  IF NOT EXISTS (SELECT 1 FROM KHOA WHERE MaKhoa = p_MaKhoa) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Khoa không tồn tại';
  END IF;
  -- Loại chính sinh viên này ra: giữ nguyên email của mình không được coi là trùng.
  IF p_Email IS NOT NULL
     AND EXISTS (SELECT 1 FROM SINHVIEN WHERE Email = p_Email AND MaSV <> p_MaSV) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Email đã được sinh viên khác sử dụng';
  END IF;

  UPDATE SINHVIEN
     SET HoTen = p_HoTen, NgaySinh = p_NgaySinh, GioiTinh = p_GioiTinh,
         Email = p_Email, NamNhapHoc = p_NamNhapHoc, MaKhoa = p_MaKhoa
   WHERE MaSV = p_MaSV;

  COMMIT;
  SET p_KetQua = 1;
  SET p_ThongBao = 'Cập nhật sinh viên thành công';
END$$


-- ---------------------------------------------------------------------
-- XÓA sinh viên: chỉ xóa được khi chưa dính dữ liệu nào (đăng ký, tài khoản).
-- Khóa SINHVIEN trước, cùng thứ tự khóa với sp_DangKyHocPhan => đăng ký và xóa cùng một sinh viên
-- phải xếp hàng: hoặc đăng ký xong rồi xóa bị chặn, hoặc xóa xong rồi đăng ký báo "không tồn tại".
-- ---------------------------------------------------------------------
CREATE PROCEDURE sp_XoaSinhVien(
  IN  p_MaSV      VARCHAR(12),
  OUT p_KetQua    TINYINT,
  OUT p_ThongBao  VARCHAR(255)
)
BEGIN
  DECLARE v_MaSV  VARCHAR(12);
  DECLARE v_Errno INT;
  DECLARE v_Msg   VARCHAR(255);

  DECLARE EXIT HANDLER FOR SQLEXCEPTION
  BEGIN
    GET DIAGNOSTICS CONDITION 1 v_Errno = MYSQL_ERRNO, v_Msg = MESSAGE_TEXT;
    ROLLBACK;
    SET p_KetQua = 0;
    SET p_ThongBao = LEFT(CASE
        WHEN v_Errno = 1062             THEN 'Dữ liệu bị trùng'
        WHEN v_Errno = 1451             THEN 'Không xóa được: sinh viên còn dữ liệu liên quan'
        WHEN v_Errno = 1452             THEN 'Dữ liệu tham chiếu không tồn tại'
        WHEN v_Errno IN (3819, 4025)    THEN 'Dữ liệu vi phạm ràng buộc CHECK của bảng'
        ELSE v_Msg
      END, 255);
  END;

  SET p_KetQua = 0;
  SET p_ThongBao = '';

  SET p_MaSV = TRIM(p_MaSV);

  START TRANSACTION;

  SELECT MaSV INTO v_MaSV FROM SINHVIEN WHERE MaSV = p_MaSV FOR UPDATE;
  IF v_MaSV IS NULL THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Sinh viên không tồn tại';
  END IF;

  -- Một quy tắc - một câu thông báo riêng, để người dùng biết phải làm gì tiếp.
  IF EXISTS (SELECT 1 FROM DANGKY WHERE MaSV = p_MaSV) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Không xóa được: sinh viên đã có đăng ký học phần';
  END IF;
  IF EXISTS (SELECT 1 FROM TAIKHOAN WHERE MaSV = p_MaSV) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Không xóa được: sinh viên còn tài khoản đăng nhập';
  END IF;

  DELETE FROM SINHVIEN WHERE MaSV = p_MaSV;

  COMMIT;
  SET p_KetQua = 1;
  SET p_ThongBao = 'Xóa sinh viên thành công';
END$$

DELIMITER ;
