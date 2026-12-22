# Hệ thống đăng ký học phần (DT04) – Đồ án Cơ sở dữ liệu, Nhóm 2

Python · Django ORM · MySQL 8. Toàn bộ quy tắc nghiệp vụ nằm trong CSDL; ứng dụng web chỉ gọi Stored Procedure và View.

## Bắt đầu nhanh

Xem [CONTRIBUTING.md](CONTRIBUTING.md) (cài đặt + quy trình Git/GitHub Desktop). Tóm tắt:

```
pip install -r requirements.txt
cp .env.example .env            # điền mật khẩu MySQL
python scripts/build_db.py --reset
python -m unittest discover -s tests -v
python manage.py runserver
```

## Tài liệu

## Tài khoản demo

Sau khi chạy `python scripts/seed_data.py`, bảng `TAIKHOAN` có 6 tài khoản đăng nhập thử (mật khẩu chung: `Demo@2026`):

| Tên đăng nhập | Vai trò |
|---|---|
| `demo_admin` | ADMIN |
| `demo_gv1`, `demo_gv2` | GIANGVIEN |
| `demo_sv1`, `demo_sv2`, `demo_sv3` | SINHVIEN |

Đây chỉ là mật khẩu demo, không dùng cho dữ liệu thật.


| File | Nội dung |
|---|---|
| [docs/ERD.md](docs/ERD.md), `docs/ERD.png` | Sơ đồ ERD 12 bảng |
| [docs/CHUAN_HOA_3NF.md](docs/CHUAN_HOA_3NF.md) | Phân tích phụ thuộc hàm, 3NF, 2 chỗ phi chuẩn hóa có chủ ý |
| [docs/TIEN_DO_GIUA_KY.md](docs/TIEN_DO_GIUA_KY.md) | Checklist từng người, kịch bản demo, câu hỏi cần chốt với thầy |
| [CLAUDE.md](CLAUDE.md) | Ngữ cảnh dự án cho Claude |

## Cấu trúc

```
database/   01_schema → 09_roles: chạy theo số thứ tự (build_db.py làm giúp)
dangky/     app Django: models (chỉ đọc), db.py (gọi SP), views, templates
config/     cấu hình Django + đọc .env
scripts/    build_db.py · check_progress.py · demo_concurrency.py
tests/      unittest chạy trên DB thật
docs/       ERD, 3NF, checklist
```

## Hiện trạng khung (TV1 đã dựng)

- Xong và đã test: lược đồ 12 bảng, `sp_DangKyHocPhan`, `sp_HuyDangKy`, 3 trigger trên DANGKY, 4 function nền, dữ liệu mẫu nhỏ, luồng web đăng ký/hủy, 18 ca test (gồm đăng ký đồng thời).
- Khung có hướng dẫn, chờ từng người làm: xem phần TODO ở đầu mỗi file `database/05`–`09` và `docs/TIEN_DO_GIUA_KY.md`.
- Khung được chạy thử trên **MariaDB 10.11**, chưa chạy trên MySQL 8. Ai cài MySQL 8 trước hãy chạy `build_db.py --reset` + test và báo kết quả cho TV1.

## Lỗi thường gặp

| Lỗi | Cách xử lý |
|---|---|
| `ERROR 1419 ... SUPER privilege and binary logging` khi tạo trigger/function | Chạy bằng `root`, hoặc `SET GLOBAL log_bin_trust_function_creators = 1;` |
| `ERROR 1418 ... DETERMINISTIC, NO SQL, or READS SQL DATA` | Function thiếu `READS SQL DATA` |
| `Access denied for user` | Sai `DB_USER`/`DB_PASSWORD` trong `.env` |
| `cryptography package is required` | `pip install cryptography` |
| Tiếng Việt thành `???` | Kết nối/bảng phải là `utf8mb4` (schema đã đặt sẵn); mở file SQL bằng UTF-8 |
