-- =====================================================================
-- 01_schema.sql                                   Người phụ trách: TV1
-- Lược đồ CSDL "Hệ thống đăng ký học phần" (DT04) - 12 bảng, chuẩn 3NF
-- Chạy được trên MySQL 8.0+ (đã thử trên MariaDB 10.11).
-- Quy ước: tên bảng IN HOA, tên cột PascalCase không dấu (MaSV, HoTen...).
-- Mọi khóa ngoại để mặc định RESTRICT (không CASCADE) -> an toàn khi có CHECK.
-- Phân tích 3NF: xem docs/CHUAN_HOA_3NF.md  |  Sơ đồ: docs/ERD.md
-- =====================================================================

CREATE DATABASE IF NOT EXISTS dkhp
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE dkhp;

-- ---------------------------------------------------------------------
-- 1. DANH MỤC
-- ---------------------------------------------------------------------
CREATE TABLE KHOA (
  MaKhoa   VARCHAR(10)  NOT NULL,
  TenKhoa  VARCHAR(100) NOT NULL,
  CONSTRAINT pk_khoa     PRIMARY KEY (MaKhoa),
  CONSTRAINT uq_khoa_ten UNIQUE (TenKhoa)
) ENGINE=InnoDB;

CREATE TABLE SINHVIEN (
  MaSV        VARCHAR(12)  NOT NULL,
  HoTen       VARCHAR(100) NOT NULL,
  NgaySinh    DATE         NULL,
  GioiTinh    VARCHAR(3)   NULL,
  Email       VARCHAR(100) NULL,
  NamNhapHoc  SMALLINT     NULL,
  MaKhoa      VARCHAR(10)  NOT NULL,
  CONSTRAINT pk_sinhvien       PRIMARY KEY (MaSV),
  CONSTRAINT uq_sinhvien_email UNIQUE (Email),
  CONSTRAINT ck_sinhvien_gt    CHECK (GioiTinh IN ('Nam', 'Nữ')),
  CONSTRAINT fk_sinhvien_khoa  FOREIGN KEY (MaKhoa) REFERENCES KHOA (MaKhoa)
) ENGINE=InnoDB;

CREATE TABLE GIANGVIEN (
  MaGV     VARCHAR(10)  NOT NULL,
  HoTen    VARCHAR(100) NOT NULL,
  Email    VARCHAR(100) NULL,
  MaKhoa   VARCHAR(10)  NOT NULL,
  CONSTRAINT pk_giangvien       PRIMARY KEY (MaGV),
  CONSTRAINT uq_giangvien_email UNIQUE (Email),
  CONSTRAINT fk_giangvien_khoa  FOREIGN KEY (MaKhoa) REFERENCES KHOA (MaKhoa)
) ENGINE=InnoDB;

CREATE TABLE MONHOC (
  MaMon          VARCHAR(10)  NOT NULL,
  TenMon         VARCHAR(100) NOT NULL,
  SoTinChi       TINYINT      NOT NULL,
  TyLeQuaTrinh   DECIMAL(3,2) NOT NULL DEFAULT 0.40,   -- điểm TK = TyLe*QT + (1-TyLe)*Thi
  MaKhoa         VARCHAR(10)  NOT NULL,
  CONSTRAINT pk_monhoc      PRIMARY KEY (MaMon),
  CONSTRAINT ck_monhoc_tc   CHECK (SoTinChi BETWEEN 1 AND 10),
  CONSTRAINT ck_monhoc_tyle CHECK (TyLeQuaTrinh BETWEEN 0 AND 1),
  CONSTRAINT fk_monhoc_khoa FOREIGN KEY (MaKhoa) REFERENCES KHOA (MaKhoa)
) ENGINE=InnoDB;

-- Quan hệ N-N tự tham chiếu: môn MaMon yêu cầu phải đạt môn MaMonTQ
CREATE TABLE MONTIENQUYET (
  MaMon     VARCHAR(10) NOT NULL,
  MaMonTQ   VARCHAR(10) NOT NULL,
  CONSTRAINT pk_montienquyet PRIMARY KEY (MaMon, MaMonTQ),
  CONSTRAINT ck_mtq_khacnhau CHECK (MaMon <> MaMonTQ),
  CONSTRAINT fk_mtq_mon      FOREIGN KEY (MaMon)   REFERENCES MONHOC (MaMon),
  CONSTRAINT fk_mtq_montq    FOREIGN KEY (MaMonTQ) REFERENCES MONHOC (MaMon)
) ENGINE=InnoDB;

CREATE TABLE HOCKY (
  MaHK           VARCHAR(10) NOT NULL,                 -- vd: '2026-1'
  NamHoc         VARCHAR(9)  NOT NULL,                 -- định dạng cố định 'YYYY-YYYY', vd '2026-2027'
  HocKySo        TINYINT     NOT NULL,                 -- 1, 2, 3 (học kỳ hè)
  NgayBatDauDK   DATETIME    NOT NULL,                 -- mở đăng ký
  NgayKetThucDK  DATETIME    NOT NULL,                 -- đóng đăng ký
  TinChiToiDa    TINYINT     NOT NULL DEFAULT 24,      -- giới hạn tín chỉ / sinh viên
  CONSTRAINT pk_hocky      PRIMARY KEY (MaHK),
  CONSTRAINT ck_hocky_nam  CHECK (NamHoc LIKE '____-____'
                                  AND CAST(RIGHT(NamHoc, 4) AS UNSIGNED) = CAST(LEFT(NamHoc, 4) AS UNSIGNED) + 1),
  CONSTRAINT ck_hocky_so   CHECK (HocKySo BETWEEN 1 AND 3),
  CONSTRAINT ck_hocky_tc   CHECK (TinChiToiDa BETWEEN 1 AND 40),
  CONSTRAINT ck_hocky_ngay CHECK (NgayKetThucDK > NgayBatDauDK)
) ENGINE=InnoDB;

CREATE TABLE PHONGHOC (
  MaPhong   VARCHAR(10) NOT NULL,
  SucChua   SMALLINT    NOT NULL,
  CONSTRAINT pk_phonghoc    PRIMARY KEY (MaPhong),
  CONSTRAINT ck_phonghoc_sc CHECK (SucChua > 0)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 2. MỞ LỚP VÀ LỊCH HỌC
-- ---------------------------------------------------------------------
CREATE TABLE LOPHOCPHAN (
  MaLop        VARCHAR(20) NOT NULL,                   -- vd: 'INT201.2026-1.01'
  MaMon        VARCHAR(10) NOT NULL,
  MaHK         VARCHAR(10) NOT NULL,
  MaGV         VARCHAR(10) NOT NULL,
  Nhom         TINYINT     NOT NULL DEFAULT 1,
  SiSoToiDa    SMALLINT    NOT NULL,
  SiSoHienTai  SMALLINT    NOT NULL DEFAULT 0,         -- cột dẫn xuất CÓ CHỦ Ý, do trigger giữ đúng
  CONSTRAINT pk_lophocphan  PRIMARY KEY (MaLop),
  CONSTRAINT uq_lhp_mon_hk_nhom UNIQUE (MaMon, MaHK, Nhom),
  CONSTRAINT ck_lhp_toida   CHECK (SiSoToiDa > 0),
  CONSTRAINT ck_lhp_hientai CHECK (SiSoHienTai >= 0 AND SiSoHienTai <= SiSoToiDa),
  CONSTRAINT fk_lhp_mon     FOREIGN KEY (MaMon) REFERENCES MONHOC (MaMon),
  CONSTRAINT fk_lhp_hk      FOREIGN KEY (MaHK)  REFERENCES HOCKY (MaHK),
  CONSTRAINT fk_lhp_gv      FOREIGN KEY (MaGV)  REFERENCES GIANGVIEN (MaGV)
) ENGINE=InnoDB;

CREATE TABLE LICHHOC (
  MaLich      INT         NOT NULL AUTO_INCREMENT,
  MaLop       VARCHAR(20) NOT NULL,
  MaPhong     VARCHAR(10) NOT NULL,
  Thu         TINYINT     NOT NULL,                    -- 2..7 = Thứ hai..Thứ bảy, 8 = Chủ nhật
  TietBatDau  TINYINT     NOT NULL,                    -- 1..12
  SoTiet      TINYINT     NOT NULL,
  CONSTRAINT pk_lichhoc    PRIMARY KEY (MaLich),
  CONSTRAINT uq_lichhoc    UNIQUE (MaLop, Thu, TietBatDau),
  CONSTRAINT ck_lichhoc_thu   CHECK (Thu BETWEEN 2 AND 8),
  CONSTRAINT ck_lichhoc_tiet  CHECK (TietBatDau BETWEEN 1 AND 12 AND SoTiet BETWEEN 1 AND 6
                                     AND TietBatDau + SoTiet - 1 <= 12),
  CONSTRAINT fk_lichhoc_lop   FOREIGN KEY (MaLop)   REFERENCES LOPHOCPHAN (MaLop),
  CONSTRAINT fk_lichhoc_phong FOREIGN KEY (MaPhong) REFERENCES PHONGHOC (MaPhong)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 3. ĐĂNG KÝ VÀ ĐIỂM
-- ---------------------------------------------------------------------
-- Hủy đăng ký = DELETE dòng ở đây (do sp_HuyDangKy làm), trigger giảm sĩ số.
CREATE TABLE DANGKY (
  MaSV        VARCHAR(12) NOT NULL,
  MaLop       VARCHAR(20) NOT NULL,
  NgayDangKy  DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT pk_dangky     PRIMARY KEY (MaSV, MaLop),
  CONSTRAINT fk_dangky_sv  FOREIGN KEY (MaSV)  REFERENCES SINHVIEN (MaSV),
  CONSTRAINT fk_dangky_lop FOREIGN KEY (MaLop) REFERENCES LOPHOCPHAN (MaLop)
) ENGINE=InnoDB;

-- 1-1 (tùy chọn) với DANGKY: dòng điểm chỉ có khi giảng viên đã nhập điểm.
CREATE TABLE DIEM (
  MaSV          VARCHAR(12)  NOT NULL,
  MaLop         VARCHAR(20)  NOT NULL,
  DiemQuaTrinh  DECIMAL(4,2) NULL,
  DiemThi       DECIMAL(4,2) NULL,
  DiemTongKet   DECIMAL(4,2) NULL,                     -- dẫn xuất CÓ CHỦ Ý: trigger tính, không nhập tay
  CONSTRAINT pk_diem     PRIMARY KEY (MaSV, MaLop),
  CONSTRAINT ck_diem_qt  CHECK (DiemQuaTrinh IS NULL OR DiemQuaTrinh BETWEEN 0 AND 10),
  CONSTRAINT ck_diem_thi CHECK (DiemThi      IS NULL OR DiemThi      BETWEEN 0 AND 10),
  CONSTRAINT ck_diem_tk  CHECK (DiemTongKet  IS NULL OR DiemTongKet  BETWEEN 0 AND 10),
  CONSTRAINT fk_diem_dangky FOREIGN KEY (MaSV, MaLop) REFERENCES DANGKY (MaSV, MaLop)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 4. TÀI KHOẢN (TV2 hoàn thiện: băm mật khẩu, phân quyền)
-- ---------------------------------------------------------------------
CREATE TABLE TAIKHOAN (
  TenDangNhap  VARCHAR(50)  NOT NULL,
  MatKhauHash  VARCHAR(255) NOT NULL,                  -- KHÔNG lưu mật khẩu thô
  VaiTro       VARCHAR(10)  NOT NULL,
  MaSV         VARCHAR(12)  NULL,
  MaGV         VARCHAR(10)  NULL,
  CONSTRAINT pk_taikhoan     PRIMARY KEY (TenDangNhap),
  CONSTRAINT uq_taikhoan_sv  UNIQUE (MaSV),
  CONSTRAINT uq_taikhoan_gv  UNIQUE (MaGV),
  CONSTRAINT ck_taikhoan_vt  CHECK (VaiTro IN ('SINHVIEN', 'GIANGVIEN', 'ADMIN')),
  CONSTRAINT fk_taikhoan_sv  FOREIGN KEY (MaSV) REFERENCES SINHVIEN (MaSV),
  CONSTRAINT fk_taikhoan_gv  FOREIGN KEY (MaGV) REFERENCES GIANGVIEN (MaGV)
) ENGINE=InnoDB;
-- Quy tắc "đúng một trong hai": SINHVIEN -> chỉ có MaSV; GIANGVIEN -> chỉ có MaGV; ADMIN -> cả hai NULL.
-- Cố ý KHÔNG dùng CHECK nhiều cột cho quy tắc này: tài liệu MySQL 8 cấm CHECK trên cột đang dùng trong
-- khóa ngoại có referential action, và không nói rõ trường hợp mặc định -> dùng trigger cho chắc chắn
-- (trg_KiemTraTaiKhoan_Insert/_Update trong 06_triggers.sql). UNIQUE(MaSV), UNIQUE(MaGV): mỗi người chỉ
-- có tối đa 1 tài khoản (nhiều NULL vẫn hợp lệ trong UNIQUE).
