# Tiến độ và checklist giữa kỳ

Cách xem tiến độ thật: `python scripts/check_progress.py` (đếm đối tượng đã tạo trong DB; **không** kiểm tra đúng/sai nên vẫn cần test + review chéo).
Gạch `[x]` khi đã **chạy test và được người khác review**.

## Việc của từng người

**TV1 – Thanh**
- [x] ERD, chuẩn hóa 3NF, `01_schema.sql`
- [x] `sp_DangKyHocPhan`, `sp_HuyDangKy` + test (có đồng thời)
- [x] Khung Django + luồng đăng ký/hủy mẫu, `build_db.py`, `check_progress.py`
- [ ] 3 SP mẫu `sp_ThemSinhVien/SuaSinhVien/XoaSinhVien` (trong `05`) + `tests/test_crud_sinhvien.py` — đã chạy test, chờ review
- [ ] `fn_QuyDoiDiem4` + `fn_TinhGPA` (trong `03`, chuyển từ TV5) + `tests/test_fn_tinhgpa.py` — đã chạy test, chờ review
- [ ] Chốt ERD cuối tuần 1 với cả nhóm (họp)
- [ ] Chuẩn bị kịch bản so sánh **có/không khóa dòng** cho demo (dùng DB riêng, bỏ `FOR UPDATE` + CHECK sĩ số) và nêu isolation level InnoDB (mặc định REPEATABLE READ)
- [ ] Giải thích được `SELECT ... FOR UPDATE`, thứ tự khóa SINHVIEN → LOPHOCPHAN, vì sao không deadlock

**TV2 – Quang** (file: `06`, `08`, `09`, `backup_restore/`)
- [ ] Review `trg_KiemTraSiSo`, `trg_CapNhatSiSo_*` mà TV1 viết mẫu
- [ ] `trg_KiemTraLichPhongGV_Insert/Update`, `trg_TinhDiemTongKet_Insert/Update`
- [ ] Index + chụp EXPLAIN trước/sau (xem lưu ý InnoDB tự tạo index cho FK trong `08_indexes.sql`)
- [ ] 3 role + tài khoản MySQL demo; review `trg_KiemTraTaiKhoan_*` (TV1 viết mẫu, có test trong `tests/test_taikhoan.py`)
- [ ] Script mysqldump / restore, thử xóa bảng rồi phục hồi
- [ ] Review SQL của cả nhóm trước khi gộp PR

**TV3 – Quân** (file: `02`, `03`, `05`, `tests/`, `scripts/seed_data.py`)
- [ ] Review/test lại 4 function mẫu (`fn_DaDatMon`, `fn_DaQuaMonTienQuyet`, `fn_TongTinChi`, `fn_TrungLich`)
- [ ] 9 SP thêm/sửa/xóa (MonHoc, LopHocPhan, LichHoc) theo mẫu 3 SP SinhVien của TV1 + `sp_NhapDiem`
- [ ] `scripts/seed_data.py` sinh dữ liệu lớn (≈ 5 khoa, 200 SV, 20 GV, 40 môn, 60 lớp, vài nghìn đăng ký), có ca gài lỗi
- [ ] Mở rộng `tests/`: mỗi quy tắc 1–9 có ca đúng + ca sai

**TV4 – Long** (file: `dangky/db.py`, `views.py`, `urls.py`)
- [ ] Đăng nhập bằng TAIKHOAN (hash mật khẩu bằng `django.contrib.auth.hashers`), phân trang theo vai trò
- [ ] Hàm `db.py` cho các SP của TV3; CRUD danh mục; trang nhập điểm giảng viên
- [ ] Ghép mã các module, giữ `main` chạy được

**TV5 – Nhi** (file: `07`, `templates/`, báo cáo, slide)
- [ ] Ghi vào báo cáo hai quy ước GPA đã chốt trong `03_functions.sql` (thang 4 theo điểm chữ; môn học lại lấy điểm cao nhất, môn rớt vẫn nằm trong mẫu số) — `fn_TinhGPA` do TV1 viết
- [ ] 3 view + `sp_ThongKeSiSo`, `sp_XepHangGPA` (RANK)
- [ ] Giao diện: thời khóa biểu, lớp còn chỗ, bảng điểm, thống kê
- [ ] Báo cáo Word + slide thuyết trình theo kịch bản demo

## Kịch bản demo (Phần 6 đề cương) – đã sẵn sàng chưa

| # | Bước | Người | Tình trạng khung |
|---|---|---|---|
| 1 | Giới thiệu ERD, 3NF | TV1 | Có sẵn `docs/` |
| 2 | Đăng ký thành công, sĩ số tăng | TV1, TV4 | Chạy được (khung web) |
| 3 | Các ca bị chặn (trùng lịch, tiên quyết, tín chỉ, ngoài hạn) | TV2, TV3 | SP chặn được; `tests/` có ca tương ứng |
| 4 | Đăng ký đồng thời | TV1, TV2 | `scripts/demo_concurrency.py`; còn thiếu bản "không khóa" |
| 5 | Nhập điểm tự tính tổng kết | TV3 | Chờ `sp_NhapDiem` + `trg_TinhDiemTongKet` |
| 6 | Báo cáo | TV5 | Chờ view/SP |
| 7 | Phân quyền | TV2 | Chờ role |
| 8 | Backup/restore | TV2 | Chờ script |
| 9 | EXPLAIN trước/sau index | TV2 | Chờ index + dữ liệu lớn |

## Điểm cần thống nhất (nhóm họp, hoặc hỏi thầy nếu không chắc)

1. **Trigger chặn "cả khi chèn trực tiếp bằng SQL"** (bước 3 của demo): đề cương mục 4.3 chỉ giao trigger chặn *lớp đầy* và *ngoài thời gian đăng ký*. Trùng lịch, thiếu tiên quyết, vượt tín chỉ hiện chỉ do SP chặn. Nếu muốn demo "chèn thẳng vẫn bị chặn" cho các ca này, TV2 mở rộng `trg_KiemTraSiSo` gọi lại `fn_*` của TV3.
2. **Hủy đăng ký ngoài thời gian đăng ký** có được không? Đề cương chỉ nói về việc đăng ký. Hiện `sp_HuyDangKy` cho hủy bất cứ lúc nào nếu chưa có điểm.
3. **Ngưỡng "đã đạt môn"**: khung dùng điểm tổng kết ≥ 4.0 (trong `fn_DaDatMon`). Đổi ở một chỗ duy nhất nếu trường quy định khác.
4. **Điểm tổng kết**: khung dùng `TyLeQuaTrinh × QT + (1 − TyLeQuaTrinh) × Thi` theo từng môn. Chốt công thức thật với thầy.
