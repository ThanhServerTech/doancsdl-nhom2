-- =====================================================================
-- 04_procedures_core.sql                          Người phụ trách: TV1
-- Hai transaction cốt lõi: đăng ký và hủy đăng ký học phần.
--
-- Cách trả kết quả: 2 tham số OUT
--     p_KetQua    1 = thành công, 0 = thất bại
--     p_ThongBao  câu thông báo tiếng Việt (ứng dụng chỉ việc hiển thị)
-- Mọi lỗi (kể cả lỗi do trigger SIGNAL) đều được bắt ở EXIT HANDLER -> ROLLBACK -> trả thông báo.
-- Lưu ý: MESSAGE_TEXT của SIGNAL tối đa 128 ký tự.
--
-- KHÓA (để xử lý đăng ký đồng thời, thứ tự khóa luôn cố định = không bị deadlock):
--   1) khóa dòng SINHVIEN  : hai yêu cầu của CÙNG một sinh viên phải xếp hàng
--                            (nếu không, 2 lớp cùng lúc có thể cùng qua kiểm tra tín chỉ/trùng lịch)
--   2) khóa dòng LOPHOCPHAN: hai sinh viên giành chỗ cuối của CÙNG một lớp phải xếp hàng
--   Hai lệnh SELECT ... FOR UPDATE nằm TRƯỚC mọi lệnh SELECT thường, để các lần đọc sau đều
--   thấy dữ liệu mới nhất (InnoDB mặc định REPEATABLE READ: ảnh chụp dữ liệu được tạo ở
--   lần đọc thường đầu tiên trong transaction).
-- =====================================================================
USE dkhp;

DROP PROCEDURE IF EXISTS sp_DangKyHocPhan;
DROP PROCEDURE IF EXISTS sp_HuyDangKy;

DELIMITER $$

CREATE PROCEDURE sp_DangKyHocPhan(
  IN  p_MaSV      VARCHAR(12),
  IN  p_MaLop     VARCHAR(20),
  OUT p_KetQua    TINYINT,
  OUT p_ThongBao  VARCHAR(255)
)
BEGIN
  DECLARE v_MaSV      VARCHAR(12);
  DECLARE v_MaMon     VARCHAR(10);
  DECLARE v_MaHK      VARCHAR(10);
  DECLARE v_SiSoToiDa SMALLINT;
  DECLARE v_SiSoHT    SMALLINT;
  DECLARE v_TinChiMon INT;
  DECLARE v_TinChiMax INT;
  DECLARE v_BatDau    DATETIME;
  DECLARE v_KetThuc   DATETIME;
  DECLARE v_Thieu     VARCHAR(100);
  DECLARE v_Msg       VARCHAR(255);

  -- Bất kỳ lỗi nào: hoàn tác tất cả, trả về thông báo (không ném lỗi ra ngoài)
  DECLARE EXIT HANDLER FOR SQLEXCEPTION
  BEGIN
    GET DIAGNOSTICS CONDITION 1 v_Msg = MESSAGE_TEXT;
    ROLLBACK;
    SET p_KetQua = 0;
    SET p_ThongBao = LEFT(v_Msg, 255);
  END;

  SET p_KetQua = 0;
  SET p_ThongBao = '';

  START TRANSACTION;

  -- (1) Khóa sinh viên, (2) khóa lớp  -- xem ghi chú đầu file
  SELECT MaSV INTO v_MaSV FROM SINHVIEN WHERE MaSV = p_MaSV FOR UPDATE;
  IF v_MaSV IS NULL THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Sinh viên không tồn tại';
  END IF;

  SELECT l.MaMon, l.MaHK, l.SiSoToiDa, l.SiSoHienTai
    INTO v_MaMon, v_MaHK, v_SiSoToiDa, v_SiSoHT
    FROM LOPHOCPHAN l
   WHERE l.MaLop = p_MaLop
     FOR UPDATE;
  IF v_MaMon IS NULL THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Lớp học phần không tồn tại';
  END IF;

  -- Quy tắc 1: trong thời gian mở đăng ký của học kỳ
  SELECT NgayBatDauDK, NgayKetThucDK, TinChiToiDa
    INTO v_BatDau, v_KetThuc, v_TinChiMax
    FROM HOCKY WHERE MaHK = v_MaHK;
  IF NOW() < v_BatDau OR NOW() > v_KetThuc THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Ngoài thời gian đăng ký của học kỳ';
  END IF;

  -- Quy tắc 6a: không đăng ký trùng môn trong cùng học kỳ (kể cả chính lớp này)
  IF EXISTS (SELECT 1
               FROM DANGKY dk JOIN LOPHOCPHAN l ON l.MaLop = dk.MaLop
              WHERE dk.MaSV = p_MaSV AND l.MaMon = v_MaMon AND l.MaHK = v_MaHK) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Đã đăng ký môn này trong học kỳ';
  END IF;

  -- Quy tắc 6b: không đăng ký lại môn đã đạt
  IF fn_DaDatMon(p_MaSV, v_MaMon) = 1 THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Đã đạt môn này, không được đăng ký lại';
  END IF;

  -- Quy tắc 3: môn tiên quyết
  IF fn_DaQuaMonTienQuyet(p_MaSV, v_MaMon) = 0 THEN
    SELECT GROUP_CONCAT(tq.MaMonTQ SEPARATOR ', ') INTO v_Thieu
      FROM MONTIENQUYET tq
     WHERE tq.MaMon = v_MaMon AND fn_DaDatMon(p_MaSV, tq.MaMonTQ) = 0;
    SET v_Msg = CONCAT('Chưa đạt môn tiên quyết: ', COALESCE(v_Thieu, '?'));
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_Msg;
  END IF;

  -- Quy tắc 4: không trùng lịch với các lớp đã đăng ký trong cùng học kỳ
  SET v_Thieu = NULL;
  SELECT GROUP_CONCAT(dk.MaLop SEPARATOR ', ') INTO v_Thieu
    FROM DANGKY dk JOIN LOPHOCPHAN l ON l.MaLop = dk.MaLop
   WHERE dk.MaSV = p_MaSV AND l.MaHK = v_MaHK
     AND fn_TrungLich(dk.MaLop, p_MaLop) = 1;
  IF v_Thieu IS NOT NULL THEN
    SET v_Msg = CONCAT('Trùng lịch học với lớp: ', v_Thieu);
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_Msg;
  END IF;

  -- Quy tắc 5: không vượt giới hạn tín chỉ của học kỳ
  SELECT SoTinChi INTO v_TinChiMon FROM MONHOC WHERE MaMon = v_MaMon;
  IF fn_TongTinChi(p_MaSV, v_MaHK) + v_TinChiMon > v_TinChiMax THEN
    SET v_Msg = CONCAT('Vượt giới hạn ', v_TinChiMax, ' tín chỉ của học kỳ');
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_Msg;
  END IF;

  -- Quy tắc 2: sĩ số (đã giữ khóa dòng lớp nên số liệu này chắc chắn mới nhất)
  IF v_SiSoHT >= v_SiSoToiDa THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Lớp đã đầy';
  END IF;

  -- Ghi đăng ký. KHÔNG tự cộng sĩ số ở đây: trigger trg_CapNhatSiSo_Insert (TV2) làm việc đó.
  INSERT INTO DANGKY (MaSV, MaLop) VALUES (p_MaSV, p_MaLop);

  COMMIT;
  SET p_KetQua = 1;
  SET p_ThongBao = 'Đăng ký thành công';
END$$


CREATE PROCEDURE sp_HuyDangKy(
  IN  p_MaSV      VARCHAR(12),
  IN  p_MaLop     VARCHAR(20),
  OUT p_KetQua    TINYINT,
  OUT p_ThongBao  VARCHAR(255)
)
BEGIN
  DECLARE v_MaLop  VARCHAR(20);
  DECLARE v_Msg    VARCHAR(255);

  DECLARE EXIT HANDLER FOR SQLEXCEPTION
  BEGIN
    GET DIAGNOSTICS CONDITION 1 v_Msg = MESSAGE_TEXT;
    ROLLBACK;
    SET p_KetQua = 0;
    SET p_ThongBao = LEFT(v_Msg, 255);
  END;

  SET p_KetQua = 0;
  SET p_ThongBao = '';

  START TRANSACTION;

  -- Khóa lớp trước (cùng thứ tự khóa với sp_DangKyHocPhan: lớp luôn sau sinh viên;
  -- ở đây chỉ cần khóa lớp vì hủy chỉ đổi sĩ số của lớp).
  SELECT MaLop INTO v_MaLop FROM LOPHOCPHAN WHERE MaLop = p_MaLop FOR UPDATE;
  IF v_MaLop IS NULL THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Lớp học phần không tồn tại';
  END IF;

  IF NOT EXISTS (SELECT 1 FROM DANGKY WHERE MaSV = p_MaSV AND MaLop = p_MaLop) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Sinh viên chưa đăng ký lớp này';
  END IF;

  -- Không cho hủy khi đã có điểm (bất kỳ cột điểm nào khác NULL)
  IF EXISTS (SELECT 1 FROM DIEM
              WHERE MaSV = p_MaSV AND MaLop = p_MaLop
                AND (DiemQuaTrinh IS NOT NULL OR DiemThi IS NOT NULL OR DiemTongKet IS NOT NULL)) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Đã có điểm, không thể hủy đăng ký';
  END IF;

  -- Dòng DIEM rỗng (nếu có) phải xóa trước vì khóa ngoại
  DELETE FROM DIEM   WHERE MaSV = p_MaSV AND MaLop = p_MaLop;
  -- Trigger trg_CapNhatSiSo_Delete (TV2) tự giảm sĩ số
  DELETE FROM DANGKY WHERE MaSV = p_MaSV AND MaLop = p_MaLop;

  COMMIT;
  SET p_KetQua = 1;
  SET p_ThongBao = 'Hủy đăng ký thành công';
END$$

DELIMITER ;
