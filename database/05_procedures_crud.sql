-- =====================================================================
-- 05_procedures_crud.sql                          Người phụ trách: TV3 (TV1 viết sẵn 3 SP mẫu)
-- Thủ tục thêm/sửa/xóa cho danh mục. SP nhập điểm đang được phân công TV2 theo thống nhất mới của nhóm.
--
-- TV1 đã viết xong 3 SP MẪU cho bảng SINHVIEN: sp_ThemSinhVien, sp_SuaSinhVien, sp_XoaSinhVien.
-- TV3: ĐỌC KỸ rồi nhân ra theo đúng khuôn cho các bảng còn lại (đặt tên đúng để
-- scripts/check_progress.py nhận ra):
--   sp_ThemMonHoc    sp_SuaMonHoc    sp_XoaMonHoc
--   sp_ThemLopHocPhan sp_SuaLopHocPhan sp_XoaLopHocPhan
--   sp_ThemLichHoc   sp_SuaLichHoc   sp_XoaLichHoc
-- LƯU Ý: sp_NhapDiem được chuyển sang Quang (TV2) theo phân công mới nhất; tài liệu repo cũ cần đồng bộ.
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


-- =====================================================================
-- PHẦN TV3: CRUD MÔN HỌC, LỚP HỌC PHẦN, LỊCH HỌC
-- Mỗi thủ tục tự quản lý transaction; lỗi được chuyển thành OUT message.
-- =====================================================================

DROP PROCEDURE IF EXISTS sp_ThemMonHoc;
DROP PROCEDURE IF EXISTS sp_SuaMonHoc;
DROP PROCEDURE IF EXISTS sp_XoaMonHoc;
DROP PROCEDURE IF EXISTS sp_ThemLopHocPhan;
DROP PROCEDURE IF EXISTS sp_SuaLopHocPhan;
DROP PROCEDURE IF EXISTS sp_XoaLopHocPhan;
DROP PROCEDURE IF EXISTS sp_ThemLichHoc;
DROP PROCEDURE IF EXISTS sp_SuaLichHoc;
DROP PROCEDURE IF EXISTS sp_XoaLichHoc;

DELIMITER $$

CREATE PROCEDURE sp_ThemMonHoc(
  IN p_MaMon VARCHAR(10), IN p_TenMon VARCHAR(100), IN p_SoTinChi TINYINT,
  IN p_TyLeQuaTrinh DECIMAL(3,2), IN p_MaKhoa VARCHAR(10),
  OUT p_KetQua TINYINT, OUT p_ThongBao VARCHAR(255)
)
BEGIN
  DECLARE v_Errno INT; DECLARE v_Msg VARCHAR(255);
  DECLARE EXIT HANDLER FOR SQLEXCEPTION
  BEGIN
    GET DIAGNOSTICS CONDITION 1 v_Errno = MYSQL_ERRNO, v_Msg = MESSAGE_TEXT;
    ROLLBACK; SET p_KetQua=0;
    SET p_ThongBao=LEFT(CASE WHEN v_Errno=1062 THEN 'Mã môn học đã tồn tại'
      WHEN v_Errno=1452 THEN 'Khoa không tồn tại'
      WHEN v_Errno IN (3819,4025) THEN 'Dữ liệu vi phạm ràng buộc môn học'
      ELSE v_Msg END,255);
  END;
  SET p_KetQua=0; SET p_ThongBao='';
  SET p_MaMon=TRIM(p_MaMon); SET p_TenMon=TRIM(p_TenMon); SET p_MaKhoa=TRIM(p_MaKhoa);
  IF p_MaMon IS NULL OR p_MaMon='' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Mã môn không được để trống'; END IF;
  IF p_TenMon IS NULL OR p_TenMon='' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Tên môn không được để trống'; END IF;
  IF p_SoTinChi IS NULL OR p_SoTinChi NOT BETWEEN 1 AND 10 THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Số tín chỉ phải từ 1 đến 10'; END IF;
  IF p_TyLeQuaTrinh IS NULL OR p_TyLeQuaTrinh NOT BETWEEN 0 AND 1 THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Tỷ lệ quá trình phải từ 0 đến 1'; END IF;
  START TRANSACTION;
  IF NOT EXISTS(SELECT 1 FROM KHOA WHERE MaKhoa=p_MaKhoa) THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Khoa không tồn tại'; END IF;
  INSERT INTO MONHOC(MaMon,TenMon,SoTinChi,TyLeQuaTrinh,MaKhoa)
  VALUES(p_MaMon,p_TenMon,p_SoTinChi,p_TyLeQuaTrinh,p_MaKhoa);
  COMMIT; SET p_KetQua=1; SET p_ThongBao='Thêm môn học thành công';
END$$

CREATE PROCEDURE sp_SuaMonHoc(
  IN p_MaMon VARCHAR(10), IN p_TenMon VARCHAR(100), IN p_SoTinChi TINYINT,
  IN p_TyLeQuaTrinh DECIMAL(3,2), IN p_MaKhoa VARCHAR(10),
  OUT p_KetQua TINYINT, OUT p_ThongBao VARCHAR(255)
)
BEGIN
  DECLARE v_Ma VARCHAR(10); DECLARE v_Errno INT; DECLARE v_Msg VARCHAR(255); DECLARE v_NotFound TINYINT DEFAULT 0;
  DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_NotFound=1;
  DECLARE EXIT HANDLER FOR SQLEXCEPTION
  BEGIN
    GET DIAGNOSTICS CONDITION 1 v_Errno=MYSQL_ERRNO,v_Msg=MESSAGE_TEXT; ROLLBACK; SET p_KetQua=0;
    SET p_ThongBao=LEFT(CASE WHEN v_Errno=1452 THEN 'Khoa không tồn tại' WHEN v_Errno IN(3819,4025) THEN 'Dữ liệu vi phạm ràng buộc môn học' ELSE v_Msg END,255);
  END;
  SET p_KetQua=0; SET p_ThongBao=''; SET p_MaMon=TRIM(p_MaMon); SET p_TenMon=TRIM(p_TenMon); SET p_MaKhoa=TRIM(p_MaKhoa);
  IF p_TenMon IS NULL OR p_TenMon='' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Tên môn không được để trống'; END IF;
  IF p_SoTinChi IS NULL OR p_SoTinChi NOT BETWEEN 1 AND 10 THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Số tín chỉ phải từ 1 đến 10'; END IF;
  IF p_TyLeQuaTrinh IS NULL OR p_TyLeQuaTrinh NOT BETWEEN 0 AND 1 THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Tỷ lệ quá trình phải từ 0 đến 1'; END IF;
  START TRANSACTION;
  SET v_NotFound=0;
  SELECT MaMon INTO v_Ma FROM MONHOC WHERE MaMon=p_MaMon FOR UPDATE;
  IF v_NotFound=1 OR v_Ma IS NULL THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Môn học không tồn tại'; END IF;
  IF NOT EXISTS(SELECT 1 FROM KHOA WHERE MaKhoa=p_MaKhoa) THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Khoa không tồn tại'; END IF;
  UPDATE MONHOC SET TenMon=p_TenMon,SoTinChi=p_SoTinChi,TyLeQuaTrinh=p_TyLeQuaTrinh,MaKhoa=p_MaKhoa WHERE MaMon=p_MaMon;
  COMMIT; SET p_KetQua=1; SET p_ThongBao='Cập nhật môn học thành công';
END$$

CREATE PROCEDURE sp_XoaMonHoc(IN p_MaMon VARCHAR(10), OUT p_KetQua TINYINT, OUT p_ThongBao VARCHAR(255))
BEGIN
  DECLARE v_Ma VARCHAR(10); DECLARE v_Errno INT; DECLARE v_Msg VARCHAR(255); DECLARE v_NotFound TINYINT DEFAULT 0;
  DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_NotFound=1;
  DECLARE EXIT HANDLER FOR SQLEXCEPTION
  BEGIN GET DIAGNOSTICS CONDITION 1 v_Errno=MYSQL_ERRNO,v_Msg=MESSAGE_TEXT; ROLLBACK; SET p_KetQua=0;
    SET p_ThongBao=LEFT(CASE WHEN v_Errno=1451 THEN 'Môn học còn dữ liệu tham chiếu' ELSE v_Msg END,255); END;
  SET p_KetQua=0; SET p_ThongBao=''; SET p_MaMon=TRIM(p_MaMon); START TRANSACTION;
  SET v_NotFound=0;
  SELECT MaMon INTO v_Ma FROM MONHOC WHERE MaMon=p_MaMon FOR UPDATE;
  IF v_NotFound=1 OR v_Ma IS NULL THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Môn học không tồn tại'; END IF;
  IF EXISTS(SELECT 1 FROM LOPHOCPHAN WHERE MaMon=p_MaMon) THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Môn học đã mở lớp học phần'; END IF;
  IF EXISTS(SELECT 1 FROM MONTIENQUYET WHERE MaMon=p_MaMon OR MaMonTQ=p_MaMon) THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Môn học đang là môn tiên quyết'; END IF;
  DELETE FROM MONHOC WHERE MaMon=p_MaMon; COMMIT; SET p_KetQua=1; SET p_ThongBao='Xóa môn học thành công';
END$$

CREATE PROCEDURE sp_ThemLopHocPhan(
  IN p_MaLop VARCHAR(20), IN p_MaMon VARCHAR(10), IN p_MaHK VARCHAR(10), IN p_MaGV VARCHAR(10),
  IN p_Nhom TINYINT, IN p_SiSoToiDa SMALLINT, OUT p_KetQua TINYINT, OUT p_ThongBao VARCHAR(255)
)
BEGIN
  DECLARE v_Errno INT; DECLARE v_Msg VARCHAR(255);
  DECLARE EXIT HANDLER FOR SQLEXCEPTION
  BEGIN GET DIAGNOSTICS CONDITION 1 v_Errno=MYSQL_ERRNO,v_Msg=MESSAGE_TEXT; ROLLBACK; SET p_KetQua=0;
    SET p_ThongBao=LEFT(CASE WHEN v_Errno=1062 THEN 'Mã lớp hoặc nhóm môn học đã tồn tại' WHEN v_Errno=1452 THEN 'Môn học, học kỳ hoặc giảng viên không tồn tại' WHEN v_Errno IN(3819,4025) THEN 'Sĩ số không hợp lệ' ELSE v_Msg END,255); END;
  SET p_KetQua=0; SET p_ThongBao=''; SET p_MaLop=TRIM(p_MaLop);
  IF p_MaLop IS NULL OR p_MaLop='' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Mã lớp không được để trống'; END IF;
  IF p_Nhom IS NULL OR p_Nhom<1 THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Nhóm lớp phải lớn hơn 0'; END IF;
  IF p_SiSoToiDa IS NULL OR p_SiSoToiDa<1 THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Sĩ số tối đa phải lớn hơn 0'; END IF;
  START TRANSACTION;
  IF NOT EXISTS(SELECT 1 FROM MONHOC WHERE MaMon=p_MaMon) THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Môn học không tồn tại'; END IF;
  IF NOT EXISTS(SELECT 1 FROM HOCKY WHERE MaHK=p_MaHK) THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Học kỳ không tồn tại'; END IF;
  IF NOT EXISTS(SELECT 1 FROM GIANGVIEN WHERE MaGV=p_MaGV) THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Giảng viên không tồn tại'; END IF;
  INSERT INTO LOPHOCPHAN(MaLop,MaMon,MaHK,MaGV,Nhom,SiSoToiDa,SiSoHienTai) VALUES(p_MaLop,p_MaMon,p_MaHK,p_MaGV,p_Nhom,p_SiSoToiDa,0);
  COMMIT; SET p_KetQua=1; SET p_ThongBao='Thêm lớp học phần thành công';
END$$

CREATE PROCEDURE sp_SuaLopHocPhan(
  IN p_MaLop VARCHAR(20), IN p_MaMon VARCHAR(10), IN p_MaHK VARCHAR(10), IN p_MaGV VARCHAR(10),
  IN p_Nhom TINYINT, IN p_SiSoToiDa SMALLINT, OUT p_KetQua TINYINT, OUT p_ThongBao VARCHAR(255)
)
BEGIN
  DECLARE v_Ma VARCHAR(20); DECLARE v_SiSo SMALLINT; DECLARE v_MonCu VARCHAR(10); DECLARE v_HKCu VARCHAR(10); DECLARE v_Errno INT; DECLARE v_Msg VARCHAR(255); DECLARE v_NotFound TINYINT DEFAULT 0;
  DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_NotFound=1;
  DECLARE EXIT HANDLER FOR SQLEXCEPTION
  BEGIN GET DIAGNOSTICS CONDITION 1 v_Errno=MYSQL_ERRNO,v_Msg=MESSAGE_TEXT; ROLLBACK; SET p_KetQua=0;
    SET p_ThongBao=LEFT(CASE WHEN v_Errno=1062 THEN 'Nhóm môn học trong kỳ đã tồn tại' WHEN v_Errno=1452 THEN 'Mã tham chiếu không tồn tại' WHEN v_Errno IN(3819,4025) THEN 'Sĩ số tối đa không hợp lệ' ELSE v_Msg END,255); END;
  SET p_KetQua=0; SET p_ThongBao=''; SET p_MaLop=TRIM(p_MaLop);
  IF p_Nhom IS NULL OR p_Nhom<1 THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Nhóm lớp phải lớn hơn 0'; END IF;
  IF p_SiSoToiDa IS NULL OR p_SiSoToiDa<1 THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Sĩ số tối đa phải lớn hơn 0'; END IF;
  START TRANSACTION;
  SET v_NotFound=0;
  SELECT MaLop,SiSoHienTai,MaMon,MaHK INTO v_Ma,v_SiSo,v_MonCu,v_HKCu FROM LOPHOCPHAN WHERE MaLop=p_MaLop FOR UPDATE;
  IF v_NotFound=1 OR v_Ma IS NULL THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Lớp học phần không tồn tại'; END IF;
  -- Lớp đã có sinh viên đăng ký thì không được đổi môn hoặc học kỳ (đăng ký, điểm, tín chỉ gắn với môn/kỳ cũ).
  -- Đã khóa dòng lớp ở trên nên không ai đăng ký chen vào giữa chừng.
  IF (p_MaMon<>v_MonCu OR p_MaHK<>v_HKCu) AND EXISTS(SELECT 1 FROM DANGKY WHERE MaLop=p_MaLop) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Lớp đã có sinh viên đăng ký, không được đổi môn học hoặc học kỳ';
  END IF;
  IF p_SiSoToiDa<v_SiSo THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Sĩ số tối đa nhỏ hơn sĩ số hiện tại'; END IF;
  IF NOT EXISTS(SELECT 1 FROM MONHOC WHERE MaMon=p_MaMon) THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Môn học không tồn tại'; END IF;
  IF NOT EXISTS(SELECT 1 FROM HOCKY WHERE MaHK=p_MaHK) THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Học kỳ không tồn tại'; END IF;
  IF NOT EXISTS(SELECT 1 FROM GIANGVIEN WHERE MaGV=p_MaGV) THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Giảng viên không tồn tại'; END IF;
  IF EXISTS(SELECT 1 FROM LICHHOC h JOIN PHONGHOC p ON p.MaPhong=h.MaPhong
             WHERE h.MaLop=p_MaLop AND p.SucChua<p_SiSoToiDa) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Sĩ số tối đa vượt sức chứa phòng đã xếp';
  END IF;
  IF EXISTS(
       SELECT 1 FROM LICHHOC own
       JOIN LICHHOC other ON other.MaLich<>own.MaLich AND other.Thu=own.Thu
          AND own.TietBatDau<other.TietBatDau+other.SoTiet
          AND other.TietBatDau<own.TietBatDau+own.SoTiet
       JOIN LOPHOCPHAN other_lop ON other_lop.MaLop=other.MaLop
      WHERE own.MaLop=p_MaLop AND other_lop.MaHK=p_MaHK
        AND (other.MaPhong=own.MaPhong OR other_lop.MaGV=p_MaGV)
  ) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Thay đổi gây trùng lịch phòng hoặc giảng viên';
  END IF;
  UPDATE LOPHOCPHAN SET MaMon=p_MaMon,MaHK=p_MaHK,MaGV=p_MaGV,Nhom=p_Nhom,SiSoToiDa=p_SiSoToiDa WHERE MaLop=p_MaLop;
  COMMIT; SET p_KetQua=1; SET p_ThongBao='Cập nhật lớp học phần thành công';
END$$

CREATE PROCEDURE sp_XoaLopHocPhan(IN p_MaLop VARCHAR(20), OUT p_KetQua TINYINT, OUT p_ThongBao VARCHAR(255))
BEGIN
  DECLARE v_Ma VARCHAR(20); DECLARE v_Errno INT; DECLARE v_Msg VARCHAR(255); DECLARE v_NotFound TINYINT DEFAULT 0;
  DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_NotFound=1;
  DECLARE EXIT HANDLER FOR SQLEXCEPTION
  BEGIN GET DIAGNOSTICS CONDITION 1 v_Errno=MYSQL_ERRNO,v_Msg=MESSAGE_TEXT; ROLLBACK; SET p_KetQua=0;
    SET p_ThongBao=LEFT(CASE WHEN v_Errno=1451 THEN 'Lớp còn dữ liệu tham chiếu' ELSE v_Msg END,255); END;
  SET p_KetQua=0; SET p_ThongBao=''; SET p_MaLop=TRIM(p_MaLop); START TRANSACTION;
  SET v_NotFound=0;
  SELECT MaLop INTO v_Ma FROM LOPHOCPHAN WHERE MaLop=p_MaLop FOR UPDATE;
  IF v_NotFound=1 OR v_Ma IS NULL THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Lớp học phần không tồn tại'; END IF;
  IF EXISTS(SELECT 1 FROM DANGKY WHERE MaLop=p_MaLop) THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Không xóa được: lớp đã có sinh viên đăng ký'; END IF;
  DELETE FROM LICHHOC WHERE MaLop=p_MaLop;
  DELETE FROM LOPHOCPHAN WHERE MaLop=p_MaLop;
  COMMIT; SET p_KetQua=1; SET p_ThongBao='Xóa lớp học phần thành công';
END$$

CREATE PROCEDURE sp_ThemLichHoc(
  IN p_MaLop VARCHAR(20), IN p_MaPhong VARCHAR(10), IN p_Thu TINYINT,
  IN p_TietBatDau TINYINT, IN p_SoTiet TINYINT, OUT p_KetQua TINYINT, OUT p_ThongBao VARCHAR(255)
)
BEGIN
  DECLARE v_Errno INT; DECLARE v_Msg VARCHAR(255); DECLARE v_MaHK VARCHAR(10); DECLARE v_MaGV VARCHAR(10); DECLARE v_SucChua SMALLINT; DECLARE v_SiSo SMALLINT; DECLARE v_NotFound TINYINT DEFAULT 0;
  DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_NotFound=1;
  DECLARE EXIT HANDLER FOR SQLEXCEPTION
  BEGIN GET DIAGNOSTICS CONDITION 1 v_Errno=MYSQL_ERRNO,v_Msg=MESSAGE_TEXT; ROLLBACK; SET p_KetQua=0;
    SET p_ThongBao=LEFT(CASE WHEN v_Errno=1452 THEN 'Lớp học hoặc phòng không tồn tại' WHEN v_Errno=1062 THEN 'Lịch học của lớp bị trùng' ELSE v_Msg END,255); END;
  SET p_KetQua=0; SET p_ThongBao=''; SET p_MaLop=TRIM(p_MaLop); SET p_MaPhong=TRIM(p_MaPhong);
  IF p_Thu IS NULL OR p_Thu NOT BETWEEN 2 AND 8 THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Thứ phải từ 2 đến 8'; END IF;
  IF p_TietBatDau IS NULL OR p_SoTiet IS NULL OR p_TietBatDau NOT BETWEEN 1 AND 12 OR p_SoTiet NOT BETWEEN 1 AND 6 OR p_TietBatDau+p_SoTiet-1>12 THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Khoảng tiết học không hợp lệ'; END IF;
  START TRANSACTION;
  -- KHÓA TRƯỚC, đúng thứ tự PHÒNG -> LỚP -> GIẢNG VIÊN (như sp_KiemTraLichHoc trong 06_triggers.sql),
  -- và mọi lệnh khóa đứng TRƯỚC mọi SELECT thường. Cùng thứ tự với trigger nên hai người xếp lịch
  -- cùng lúc chỉ xếp hàng chờ nhau, không khóa chéo (deadlock).
  SET v_NotFound=0;
  SELECT SucChua INTO v_SucChua FROM PHONGHOC WHERE MaPhong=p_MaPhong FOR UPDATE;
  IF v_NotFound=1 OR v_SucChua IS NULL THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Phòng học không tồn tại'; END IF;
  SET v_NotFound=0;
  SELECT MaHK,MaGV,SiSoToiDa INTO v_MaHK,v_MaGV,v_SiSo FROM LOPHOCPHAN WHERE MaLop=p_MaLop LOCK IN SHARE MODE;
  IF v_NotFound=1 OR v_MaHK IS NULL THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Lớp học phần không tồn tại'; END IF;
  SELECT MaGV INTO v_MaGV FROM GIANGVIEN WHERE MaGV=v_MaGV FOR UPDATE;
  IF v_SucChua<v_SiSo THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Sức chứa phòng nhỏ hơn sĩ số lớp'; END IF;
  IF EXISTS(SELECT 1 FROM LICHHOC x JOIN LOPHOCPHAN l ON l.MaLop=x.MaLop WHERE l.MaHK=v_MaHK AND x.MaPhong=p_MaPhong AND x.Thu=p_Thu AND x.TietBatDau<p_TietBatDau+p_SoTiet AND p_TietBatDau<x.TietBatDau+x.SoTiet) THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Phòng đã có lịch trong khoảng tiết này'; END IF;
  IF EXISTS(SELECT 1 FROM LICHHOC x JOIN LOPHOCPHAN l ON l.MaLop=x.MaLop WHERE l.MaHK=v_MaHK AND l.MaGV=v_MaGV AND x.Thu=p_Thu AND x.TietBatDau<p_TietBatDau+p_SoTiet AND p_TietBatDau<x.TietBatDau+x.SoTiet) THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Giảng viên đã có lịch trong khoảng tiết này'; END IF;
  INSERT INTO LICHHOC(MaLop,MaPhong,Thu,TietBatDau,SoTiet) VALUES(p_MaLop,p_MaPhong,p_Thu,p_TietBatDau,p_SoTiet);
  COMMIT; SET p_KetQua=1; SET p_ThongBao='Thêm lịch học thành công';
END$$

CREATE PROCEDURE sp_SuaLichHoc(
  IN p_MaLich INT, IN p_MaLop VARCHAR(20), IN p_MaPhong VARCHAR(10), IN p_Thu TINYINT,
  IN p_TietBatDau TINYINT, IN p_SoTiet TINYINT, OUT p_KetQua TINYINT, OUT p_ThongBao VARCHAR(255)
)
BEGIN
  DECLARE v_Ma INT; DECLARE v_MaHK VARCHAR(10); DECLARE v_MaGV VARCHAR(10); DECLARE v_SucChua SMALLINT; DECLARE v_SiSo SMALLINT; DECLARE v_Errno INT; DECLARE v_Msg VARCHAR(255); DECLARE v_NotFound TINYINT DEFAULT 0;
  DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_NotFound=1;
  DECLARE EXIT HANDLER FOR SQLEXCEPTION
  BEGIN GET DIAGNOSTICS CONDITION 1 v_Errno=MYSQL_ERRNO,v_Msg=MESSAGE_TEXT; ROLLBACK; SET p_KetQua=0;
    SET p_ThongBao=LEFT(CASE WHEN v_Errno=1452 THEN 'Lớp học hoặc phòng không tồn tại' WHEN v_Errno=1062 THEN 'Lịch học bị trùng khóa' ELSE v_Msg END,255); END;
  SET p_KetQua=0; SET p_ThongBao=''; SET p_MaLop=TRIM(p_MaLop); SET p_MaPhong=TRIM(p_MaPhong);
  IF p_Thu IS NULL OR p_Thu NOT BETWEEN 2 AND 8 THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Thứ phải từ 2 đến 8'; END IF;
  IF p_TietBatDau IS NULL OR p_SoTiet IS NULL OR p_TietBatDau NOT BETWEEN 1 AND 12 OR p_SoTiet NOT BETWEEN 1 AND 6 OR p_TietBatDau+p_SoTiet-1>12 THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Khoảng tiết học không hợp lệ'; END IF;
  START TRANSACTION;
  -- KHÓA TRƯỚC, đúng thứ tự PHÒNG (phòng mới) -> dòng lịch đang sửa -> LỚP -> GIẢNG VIÊN,
  -- mọi lệnh khóa đứng TRƯỚC mọi SELECT thường (xem comment ở sp_KiemTraLichHoc trong 06_triggers.sql).
  SET v_NotFound=0;
  SELECT SucChua INTO v_SucChua FROM PHONGHOC WHERE MaPhong=p_MaPhong FOR UPDATE;
  IF v_NotFound=1 OR v_SucChua IS NULL THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Phòng học không tồn tại'; END IF;
  SET v_NotFound=0;
  SELECT MaLich INTO v_Ma FROM LICHHOC WHERE MaLich=p_MaLich FOR UPDATE;
  IF v_NotFound=1 OR v_Ma IS NULL THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Lịch học không tồn tại'; END IF;
  SET v_NotFound=0;
  SELECT MaHK,MaGV,SiSoToiDa INTO v_MaHK,v_MaGV,v_SiSo FROM LOPHOCPHAN WHERE MaLop=p_MaLop LOCK IN SHARE MODE;
  IF v_NotFound=1 OR v_MaHK IS NULL THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Lớp học phần không tồn tại'; END IF;
  SELECT MaGV INTO v_MaGV FROM GIANGVIEN WHERE MaGV=v_MaGV FOR UPDATE;
  IF v_SucChua<v_SiSo THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Sức chứa phòng nhỏ hơn sĩ số lớp'; END IF;
  IF EXISTS(SELECT 1 FROM LICHHOC x JOIN LOPHOCPHAN l ON l.MaLop=x.MaLop WHERE x.MaLich<>p_MaLich AND l.MaHK=v_MaHK AND x.MaPhong=p_MaPhong AND x.Thu=p_Thu AND x.TietBatDau<p_TietBatDau+p_SoTiet AND p_TietBatDau<x.TietBatDau+x.SoTiet) THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Phòng đã có lịch trong khoảng tiết này'; END IF;
  IF EXISTS(SELECT 1 FROM LICHHOC x JOIN LOPHOCPHAN l ON l.MaLop=x.MaLop WHERE x.MaLich<>p_MaLich AND l.MaHK=v_MaHK AND l.MaGV=v_MaGV AND x.Thu=p_Thu AND x.TietBatDau<p_TietBatDau+p_SoTiet AND p_TietBatDau<x.TietBatDau+x.SoTiet) THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Giảng viên đã có lịch trong khoảng tiết này'; END IF;
  UPDATE LICHHOC SET MaLop=p_MaLop,MaPhong=p_MaPhong,Thu=p_Thu,TietBatDau=p_TietBatDau,SoTiet=p_SoTiet WHERE MaLich=p_MaLich;
  COMMIT; SET p_KetQua=1; SET p_ThongBao='Cập nhật lịch học thành công';
END$$

CREATE PROCEDURE sp_XoaLichHoc(IN p_MaLich INT, OUT p_KetQua TINYINT, OUT p_ThongBao VARCHAR(255))
BEGIN
  DECLARE v_Ma INT; DECLARE v_Errno INT; DECLARE v_Msg VARCHAR(255); DECLARE v_NotFound TINYINT DEFAULT 0;
  DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_NotFound=1;
  DECLARE EXIT HANDLER FOR SQLEXCEPTION
  BEGIN GET DIAGNOSTICS CONDITION 1 v_Errno=MYSQL_ERRNO,v_Msg=MESSAGE_TEXT; ROLLBACK; SET p_KetQua=0; SET p_ThongBao=LEFT(v_Msg,255); END;
  SET p_KetQua=0; SET p_ThongBao=''; START TRANSACTION;
  SET v_NotFound=0;
  SELECT MaLich INTO v_Ma FROM LICHHOC WHERE MaLich=p_MaLich FOR UPDATE;
  IF v_NotFound=1 OR v_Ma IS NULL THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Lịch học không tồn tại'; END IF;
  DELETE FROM LICHHOC WHERE MaLich=p_MaLich;
  COMMIT; SET p_KetQua=1; SET p_ThongBao='Xóa lịch học thành công';
END$$

-- ---------------------------------------------------------------------
-- sp_NhapDiem (TV2): giảng viên nhập / sửa điểm quá trình và điểm thi của MỘT sinh viên trong MỘT lớp.
--   - Chỉ nhập được khi sinh viên ĐÃ đăng ký lớp đó (có dòng DANGKY).
--   - Điểm phải từ 0 đến 10. Tham số điểm = NULL nghĩa là "giữ nguyên điểm đó" (nhập điểm quá trình
--     trước, điểm thi sau); phải có ít nhất một điểm khác NULL. Muốn xóa điểm đã nhập: sửa trực tiếp ở CSDL.
--   - KHÔNG có tham số DiemTongKet: trigger trg_TinhDiemTongKet_* tự tính (06_triggers.sql).
--   - Chưa có dòng DIEM thì thêm mới, có rồi thì sửa (một SP phục vụ cả nhập lần đầu và sửa điểm).
-- Thứ tự khóa: LOPHOCPHAN (chia sẻ) -> DANGKY (FOR UPDATE) -> DIEM (FOR UPDATE), CÙNG thứ tự với sp_HuyDangKy
--   (khóa lớp trước) nên hai thủ tục xếp hàng chứ không chờ nhau vòng tròn (deadlock). Hai giảng viên cùng nhập
--   điểm cho CÙNG một sinh viên-lớp thì xếp hàng ở khóa DANGKY. Các lệnh khóa đứng TRƯỚC mọi SELECT thường.
-- Kiểm tra đầu vào (không cần đọc CSDL) làm trước START TRANSACTION. Điểm nhận kiểu DECIMAL(10,2) để điểm
--   sai như 100 vẫn vào được thủ tục và bị từ chối bằng câu tiếng Việt (DECIMAL(4,2) sẽ lỗi từ lúc gọi).
-- ---------------------------------------------------------------------
DELIMITER $$

CREATE PROCEDURE sp_NhapDiem(
  IN  p_MaSV         VARCHAR(12),
  IN  p_MaLop        VARCHAR(20),
  IN  p_DiemQuaTrinh DECIMAL(10,2),
  IN  p_DiemThi      DECIMAL(10,2),
  OUT p_KetQua       TINYINT,
  OUT p_ThongBao     VARCHAR(255)
)
BEGIN
  DECLARE v_MaLop  VARCHAR(20);
  DECLARE v_MaSV   VARCHAR(12);
  DECLARE v_CoDiem INT;
  DECLARE v_TongKet DECIMAL(4,2);
  DECLARE v_Errno  INT;
  DECLARE v_Msg    VARCHAR(255);

  DECLARE EXIT HANDLER FOR SQLEXCEPTION
  BEGIN
    GET DIAGNOSTICS CONDITION 1 v_Errno = MYSQL_ERRNO, v_Msg = MESSAGE_TEXT;
    ROLLBACK;
    SET p_KetQua = 0;
    SET p_ThongBao = LEFT(CASE
        WHEN v_Errno = 1062          THEN 'Dữ liệu bị trùng'
        WHEN v_Errno = 1452          THEN 'Sinh viên chưa đăng ký lớp này'
        WHEN v_Errno = 1213          THEN 'Hệ thống đang bận xử lý đồng thời, vui lòng thử lại'
        WHEN v_Errno IN (3819, 4025) THEN 'Điểm vi phạm ràng buộc CHECK của bảng'
        ELSE v_Msg
      END, 255);
  END;

  SET p_KetQua = 0;
  SET p_ThongBao = '';

  SET p_MaSV  = TRIM(p_MaSV);
  SET p_MaLop = TRIM(p_MaLop);

  -- 1) Kiểm tra đầu vào, chưa cần đọc CSDL
  IF p_MaSV IS NULL OR p_MaSV = '' OR p_MaLop IS NULL OR p_MaLop = '' THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Mã sinh viên và mã lớp không được để trống';
  END IF;
  IF p_DiemQuaTrinh IS NULL AND p_DiemThi IS NULL THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Phải nhập ít nhất một điểm (quá trình hoặc thi)';
  END IF;
  IF p_DiemQuaTrinh IS NOT NULL AND (p_DiemQuaTrinh < 0 OR p_DiemQuaTrinh > 10) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Điểm quá trình phải nằm trong khoảng 0 đến 10';
  END IF;
  IF p_DiemThi IS NOT NULL AND (p_DiemThi < 0 OR p_DiemThi > 10) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Điểm thi phải nằm trong khoảng 0 đến 10';
  END IF;

  START TRANSACTION;

  -- 2) KHÓA TRƯỚC (lớp -> đăng ký -> điểm), kiểm tra bằng SELECT thường SAU
  SELECT MaLop INTO v_MaLop FROM LOPHOCPHAN WHERE MaLop = p_MaLop LOCK IN SHARE MODE;
  IF v_MaLop IS NULL THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Lớp học phần không tồn tại';
  END IF;

  SELECT MaSV INTO v_MaSV FROM DANGKY WHERE MaSV = p_MaSV AND MaLop = p_MaLop FOR UPDATE;
  IF v_MaSV IS NULL THEN
    IF NOT EXISTS (SELECT 1 FROM SINHVIEN WHERE MaSV = p_MaSV) THEN
      SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Sinh viên không tồn tại';
    END IF;
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Sinh viên chưa đăng ký lớp này, không nhập được điểm';
  END IF;

  SELECT COUNT(*) INTO v_CoDiem FROM DIEM WHERE MaSV = p_MaSV AND MaLop = p_MaLop FOR UPDATE;

  -- 3) Ghi điểm. DiemTongKet do trigger tính, không ghi ở đây.
  IF v_CoDiem = 0 THEN
    INSERT INTO DIEM (MaSV, MaLop, DiemQuaTrinh, DiemThi) VALUES (p_MaSV, p_MaLop, p_DiemQuaTrinh, p_DiemThi);
  ELSE
    UPDATE DIEM
       SET DiemQuaTrinh = COALESCE(p_DiemQuaTrinh, DiemQuaTrinh),
           DiemThi      = COALESCE(p_DiemThi, DiemThi)
     WHERE MaSV = p_MaSV AND MaLop = p_MaLop;
  END IF;

  SELECT DiemTongKet INTO v_TongKet FROM DIEM WHERE MaSV = p_MaSV AND MaLop = p_MaLop;

  COMMIT;
  SET p_KetQua = 1;
  SET p_ThongBao = CONCAT(IF(v_CoDiem = 0, 'Nhập điểm thành công', 'Cập nhật điểm thành công'),
                          '. Điểm tổng kết: ', IFNULL(CAST(v_TongKet AS CHAR), 'chưa đủ điểm'));
END$$

DELIMITER ;
