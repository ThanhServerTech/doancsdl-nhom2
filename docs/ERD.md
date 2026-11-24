# Sơ đồ ERD – Hệ thống đăng ký học phần (12 bảng)

GitHub tự vẽ sơ đồ Mermaid bên dưới. Ảnh để chèn vào báo cáo/slide: [ERD.png](ERD.png) (độ phân giải cao) hoặc [ERD.svg](ERD.svg) (vector, phóng to không vỡ, chèn vào Word/PowerPoint được). Nguồn để sửa: [ERD.mmd](ERD.mmd).
Khi sửa `01_schema.sql` nhớ sửa `ERD.mmd` (chỉ TV1 được chốt thay đổi lược đồ).

```mermaid
erDiagram
    KHOA ||--o{ SINHVIEN : "có"
    KHOA ||--o{ GIANGVIEN : "có"
    KHOA ||--o{ MONHOC : "quản lý"
    MONHOC ||--o{ MONTIENQUYET : "môn chính"
    MONHOC ||--o{ MONTIENQUYET : "là tiên quyết của"
    MONHOC ||--o{ LOPHOCPHAN : "được mở thành"
    HOCKY ||--o{ LOPHOCPHAN : "gồm"
    GIANGVIEN ||--o{ LOPHOCPHAN : "dạy"
    LOPHOCPHAN ||--o{ LICHHOC : "có lịch"
    PHONGHOC ||--o{ LICHHOC : "chứa"
    SINHVIEN ||--o{ DANGKY : "đăng ký"
    LOPHOCPHAN ||--o{ DANGKY : "được đăng ký"
    DANGKY ||--o| DIEM : "có điểm"
    SINHVIEN |o--o| TAIKHOAN : "tài khoản SV"
    GIANGVIEN |o--o| TAIKHOAN : "tài khoản GV"

    KHOA {
        varchar(10) MaKhoa PK
        varchar(100) TenKhoa UK
    }
    SINHVIEN {
        varchar(12) MaSV PK
        varchar(100) HoTen
        date NgaySinh
        varchar(3) GioiTinh "Nam hoặc Nữ"
        varchar(100) Email UK
        smallint NamNhapHoc
        varchar(10) MaKhoa FK
    }
    GIANGVIEN {
        varchar(10) MaGV PK
        varchar(100) HoTen
        varchar(100) Email UK
        varchar(10) MaKhoa FK
    }
    MONHOC {
        varchar(10) MaMon PK
        varchar(100) TenMon
        tinyint SoTinChi "1 đến 10"
        decimal(3,2) TyLeQuaTrinh "0 đến 1, mặc định 0.40"
        varchar(10) MaKhoa FK
    }
    MONTIENQUYET {
        varchar(10) MaMon PK, FK
        varchar(10) MaMonTQ PK, FK
    }
    HOCKY {
        varchar(10) MaHK PK "vd 2026-1"
        varchar(9) NamHoc "YYYY-YYYY"
        tinyint HocKySo "1, 2, 3"
        datetime NgayBatDauDK
        datetime NgayKetThucDK
        tinyint TinChiToiDa "mặc định 24"
    }
    PHONGHOC {
        varchar(10) MaPhong PK
        smallint SucChua
    }
    LOPHOCPHAN {
        varchar(20) MaLop PK
        varchar(10) MaMon FK
        varchar(10) MaHK FK
        varchar(10) MaGV FK
        tinyint Nhom
        smallint SiSoToiDa
        smallint SiSoHienTai "dẫn xuất, trigger giữ đúng"
    }
    LICHHOC {
        int MaLich PK
        varchar(20) MaLop FK
        varchar(10) MaPhong FK
        tinyint Thu "2 đến 8"
        tinyint TietBatDau "1 đến 12"
        tinyint SoTiet "1 đến 6"
    }
    DANGKY {
        varchar(12) MaSV PK, FK
        varchar(20) MaLop PK, FK
        datetime NgayDangKy
    }
    DIEM {
        varchar(12) MaSV PK, FK "FK ghép (MaSV, MaLop) tới DANGKY"
        varchar(20) MaLop PK, FK
        decimal(4,2) DiemQuaTrinh "0 đến 10"
        decimal(4,2) DiemThi "0 đến 10"
        decimal(4,2) DiemTongKet "dẫn xuất, trigger tính"
    }
    TAIKHOAN {
        varchar(50) TenDangNhap PK
        varchar(255) MatKhauHash
        varchar(10) VaiTro "SINHVIEN, GIANGVIEN, ADMIN"
        varchar(12) MaSV FK, UK "NULL nếu GV/admin"
        varchar(10) MaGV FK, UK "NULL nếu SV/admin"
    }
```

## Cách đọc nhanh

| Quan hệ | Ý nghĩa |
|---|---|
| KHOA 1–N SINHVIEN / GIANGVIEN / MONHOC | mỗi sinh viên, giảng viên, môn thuộc đúng một khoa |
| MONHOC N–N MONHOC (qua MONTIENQUYET) | môn A yêu cầu đạt môn B |
| MONHOC, HOCKY, GIANGVIEN 1–N LOPHOCPHAN | lớp học phần = một môn, mở trong một học kỳ, một giảng viên dạy |
| LOPHOCPHAN 1–N LICHHOC N–1 PHONGHOC | một lớp có nhiều buổi/tuần, mỗi buổi một phòng |
| SINHVIEN N–N LOPHOCPHAN (qua DANGKY) | đăng ký học phần |
| DANGKY 1–0..1 DIEM | điểm chỉ có sau khi giảng viên nhập |
| SINHVIEN/GIANGVIEN 0..1–0..1 TAIKHOAN | admin không gắn với sinh viên hay giảng viên nào |

Chi tiết cột, kiểu dữ liệu, ràng buộc: `database/01_schema.sql`. Chuẩn hóa: [CHUAN_HOA_3NF.md](CHUAN_HOA_3NF.md).

## Các điểm thiết kế dễ bị hỏi

- **TAIKHOAN gắn với người nào?** Hai cột `MaSV`, `MaGV` đều cho phép NULL và đều UNIQUE. Quy tắc "SINHVIEN → chỉ MaSV, GIANGVIEN → chỉ MaGV, ADMIN → không có cả hai" do trigger `trg_KiemTraTaiKhoan_Insert/_Update` bảo đảm. Không dùng CHECK vì MySQL 8 hạn chế CHECK trên cột khóa ngoại.
- **DIEM và DANGKY:** khóa ngoại **ghép** `DIEM(MaSV, MaLop) → DANGKY(MaSV, MaLop)`, nên không thể có điểm nếu chưa đăng ký. Hủy đăng ký chỉ được khi chưa có điểm (`sp_HuyDangKy`).
- **Vì sao không có cột trạng thái đăng ký/hủy?** Hủy = xóa dòng DANGKY, nên `SiSoHienTai` luôn bằng số dòng DANGKY và mọi truy vấn đơn giản hơn. Muốn lưu lịch sử hủy thì làm bảng nhật ký thao tác (chức năng mở rộng trong đề cương), không thêm trạng thái vào DANGKY.
- **Kiểu dữ liệu:** `GioiTinh` là `varchar(3)` chỉ nhận `Nam`/`Nữ`; `NamHoc` luôn có dạng `YYYY-YYYY` với năm sau bằng năm trước + 1 (CHECK ở schema); điểm là `decimal(4,2)` trong khoảng 0–10; `TyLeQuaTrinh` là `decimal(3,2)` trong khoảng 0–1.
