# Chuẩn hóa đến 3NF – Hệ thống đăng ký học phần

Người phụ trách: TV1. Sơ đồ: [ERD.md](ERD.md). DDL: `database/01_schema.sql`.

## 1. Cách kiểm tra (để trả lời thầy)

- **1NF**: mọi cột là giá trị đơn, không có nhóm lặp. Ví dụ không lưu "danh sách môn tiên quyết" trong một ô mà tách thành bảng `MONTIENQUYET`.
- **2NF**: không có thuộc tính không khóa phụ thuộc *một phần* vào khóa ghép. Chỉ cần xét bảng có khóa ghép: `MONTIENQUYET`, `DANGKY`, `DIEM`.
- **3NF**: không có thuộc tính không khóa phụ thuộc bắc cầu vào khóa (không có phụ thuộc hàm giữa hai cột không khóa).

## 2. Phụ thuộc hàm và kết luận từng bảng

| Bảng | Khóa | Phụ thuộc hàm (đều từ khóa) | 2NF | 3NF |
|---|---|---|---|---|
| KHOA | MaKhoa | MaKhoa → TenKhoa | đạt (khóa đơn) | đạt |
| SINHVIEN | MaSV | MaSV → HoTen, NgaySinh, GioiTinh, Email, NamNhapHoc, MaKhoa | đạt | đạt: tên khoa **không** lưu ở đây, chỉ lưu MaKhoa |
| GIANGVIEN | MaGV | MaGV → HoTen, Email, MaKhoa | đạt | đạt |
| MONHOC | MaMon | MaMon → TenMon, SoTinChi, TyLeQuaTrinh, MaKhoa | đạt | đạt |
| MONTIENQUYET | (MaMon, MaMonTQ) | không có thuộc tính không khóa | đạt | đạt |
| HOCKY | MaHK | MaHK → NamHoc, HocKySo, NgayBatDauDK, NgayKetThucDK, TinChiToiDa | đạt | đạt: **không** có cột TenHK, vì TenHK suy ra từ (NamHoc, HocKySo) sẽ là phụ thuộc bắc cầu |
| PHONGHOC | MaPhong | MaPhong → SucChua | đạt | đạt |
| LOPHOCPHAN | MaLop | MaLop → MaMon, MaHK, MaGV, Nhom, SiSoToiDa, SiSoHienTai | đạt | đạt (xem lưu ý 1 về SiSoHienTai). Khóa dự tuyển (MaMon, MaHK, Nhom) có UNIQUE |
| LICHHOC | MaLich | MaLich → MaLop, MaPhong, Thu, TietBatDau, SoTiet | đạt | đạt: SucChua nằm ở PHONGHOC, không lặp ở đây |
| DANGKY | (MaSV, MaLop) | MaSV,MaLop → NgayDangKy | đạt: NgayDangKy cần cả hai cột | đạt |
| DIEM | (MaSV, MaLop) | MaSV,MaLop → DiemQuaTrinh, DiemThi, DiemTongKet | đạt | đạt về hình thức, nhưng xem lưu ý 2 |
| TAIKHOAN | TenDangNhap | TenDangNhap → MatKhauHash, VaiTro, MaSV, MaGV | đạt | đạt. MaSV/MaGV cho phép NULL; quy tắc "đúng một trong hai theo VaiTro" do trigger bảo đảm |

**Điểm mấu chốt cần nói khi bảo vệ:** các thông tin như tên khoa, tên môn, số tín chỉ, tên giảng viên, sức chứa phòng chỉ lưu **một nơi**; nơi khác chỉ giữ khóa ngoại. Nhờ vậy sửa một lần là đúng ở mọi chỗ (tránh dị thường cập nhật, xóa, chèn).

## 3. Hai chỗ phi chuẩn hóa CÓ CHỦ Ý (phải nêu rõ, đừng giấu)

1. **LOPHOCPHAN.SiSoHienTai** = số dòng DANGKY của lớp. Đây là dữ liệu dẫn xuất (lặp thông tin giữa hai bảng). Lý do giữ: kiểm tra "lớp đầy" nhanh và là chỗ để khóa dòng (`SELECT ... FOR UPDATE`) khi đăng ký đồng thời. Cách giữ đúng: trigger `trg_CapNhatSiSo_Insert/Delete` + `CHECK (SiSoHienTai <= SiSoToiDa)`. Câu lệnh kiểm tra/sửa nằm cuối `02_seed_min.sql`, và `tests/` kiểm tra điều này sau mỗi ca test.
2. **DIEM.DiemTongKet** được tính từ DiemQuaTrinh, DiemThi và MONHOC.TyLeQuaTrinh. Về lý thuyết cột này là phụ thuộc vào hai cột không khóa → vi phạm 3NF nếu xét chặt. Lý do giữ: lưu sẵn để tính GPA/xếp hạng nhanh và cố định điểm đã công bố. Cách giữ đúng: trigger `trg_TinhDiemTongKet` tự ghi đè, không cho nhập tay. Nếu thầy hỏi, phương án thuần 3NF là bỏ cột và tính trong view `vw_BangDiemSV`.

## 4. Ràng buộc không biểu diễn được bằng khóa (do trigger/SP bảo đảm)

Không trùng lịch, không trùng phòng/giảng viên, đủ tiên quyết, không vượt tín chỉ, không đăng ký lại môn đã đạt: các quy tắc này cần so sánh nhiều dòng/bảng nên không thể là khóa hay CHECK; đây chính là lý do đề tài có SP, function và trigger.
