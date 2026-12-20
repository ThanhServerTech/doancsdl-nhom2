# Sao lưu và phục hồi (TV2)

Toàn bộ logic nằm trong `backup_restore.py` (Python, đọc `.env` như các script khác, tự tìm `mysqldump`/`mysql`
kể cả trong `C:\Program Files\MySQL\...`). Các file `.bat`/`.sh` chỉ là lớp bọc để gõ cho ngắn.

| Việc | Windows (Command Prompt, tại thư mục gốc repo) | Linux/macOS |
|---|---|---|
| Sao lưu | `database\backup_restore\backup.bat` | `database/backup_restore/backup.sh` |
| Phục hồi từ bản mới nhất | `database\backup_restore\restore.bat` | `.../restore.sh` |
| Phục hồi từ file chỉ định | `database\backup_restore\restore.bat backups\dkhp_20261220_101500.sql` | `.../restore.sh backups/dkhp_....sql` |
| Đối chiếu DB hiện tại với bản sao lưu | `database\backup_restore\kiem_tra.bat` | `.../kiem_tra.sh` |
| Demo "xóa bảng → phục hồi" | `database\backup_restore\demo_phuc_hoi.bat` | `.../demo_phuc_hoi.sh` |

**Linux/macOS/Git Bash:** (script tự thử `python3`, `python`, `py` nên chạy được cả trong Git Bash trên Windows) các file `.sh` đã được đặt quyền chạy trong git (mode 755). Nếu máy báo
`Permission denied` (vd sau khi giải nén zip) thì chạy bằng `bash database/backup_restore/backup.sh`, hoặc
`chmod +x database/backup_restore/*.sh` một lần.

Tùy chọn: `--db TÊN`, `--thu-muc ĐƯỜNG_DẪN` (mặc định `backups/`), `--db-dich TÊN` (phục hồi sang DB khác để thử mà
không đụng DB thật), `--yes` (không hỏi xác nhận). Xem `python database/backup_restore/backup_restore.py --help`.

**Mỗi bản sao lưu là một file `backups/dkhp_YYYYMMDD_HHMMSS.sql`** (đã bị `.gitignore` chặn, không commit). Cuối file có
một dòng chú thích `-- DAU_VAN_TAY_JSON: {...}` ghi số dòng và CHECKSUM từng bảng, tên các thủ tục/hàm/trigger/view
lúc sao lưu; `mysql` bỏ qua dòng này khi nạp. Phục hồi xong, script so lại với dòng đó và in `KHỚP` hoặc liệt kê chỗ lệch.

Lệnh nền mà script thực chất chạy:
```
mysqldump --single-transaction --routines --triggers --events --default-character-set=utf8mb4 --result-file=<file> dkhp
mysql --default-character-set=utf8mb4 dkhp < <file>          (sau DROP DATABASE + CREATE DATABASE utf8mb4)
```

## Lưu ý khi dùng
- **Không dùng `mysqldump ... > file` trong PowerShell**: PowerShell ghi file bằng UTF-16 làm hỏng tiếng Việt. Script dùng `--result-file`.
- Mật khẩu lấy từ `.env`, truyền qua biến môi trường `MYSQL_PWD` cho tiến trình con, không hiện trên dòng lệnh.
- **Bản sao lưu một database không chứa tài khoản/role** (chúng nằm ngoài database). Sau khi phục hồi sang máy khác
  hãy chạy lại `database/09_roles_permissions.sql` (hoặc `python scripts/build_db.py` chỉ cho file 09).
- Thủ tục/trigger được ghi với `DEFINER` là tài khoản đã sao lưu (thường `root`); phục hồi bằng `root` là đúng nhất.
- Phục hồi **xóa hẳn** database đích rồi nạp lại, nên script luôn hỏi gõ `dong y` (trừ khi có `--yes`).

## Trả lời khi bảo vệ
**`--single-transaction` làm gì?** Với bảng InnoDB, mysqldump mở một transaction ở mức REPEATABLE READ và đọc mọi bảng
từ cùng một "ảnh chụp" dữ liệu tại một thời điểm, nên bản sao lưu nhất quán giữa các bảng mà **không phải khóa bảng**:
sinh viên vẫn đăng ký được trong lúc sao lưu. Chỉ đúng với InnoDB (bảng MyISAM không có transaction), và nếu trong lúc
dump có người `ALTER/DROP TABLE` thì ảnh chụp có thể hỏng.

**Vì sao cần `--routines --triggers`?** `mysqldump` mặc định **bỏ qua stored procedure và function** (và event). Thiếu
`--routines` thì sau phục hồi mất `sp_DangKyHocPhan`, `fn_TinhGPA`...: bảng còn đủ nhưng hệ thống không chạy được. Trigger
thì mặc định có nhưng ghi rõ cho chắc. Trong demo: 13 thủ tục/hàm và 9 trigger, trước và sau phục hồi đều đủ.

**Sao lưu logic khác sao lưu vật lý?** Logic (mysqldump) xuất ra các câu lệnh SQL `CREATE`/`INSERT`: dễ đọc, sửa được,
chuyển được giữa phiên bản/hệ điều hành/MySQL↔MariaDB, nhưng phục hồi chậm vì phải chạy lại từng câu và dựng lại index. Vật lý
(chép file dữ liệu `.ibd`, XtraBackup, snapshot đĩa) rất nhanh với DB lớn và giữ nguyên mọi thứ, nhưng gắn với đúng phiên bản,
cấu hình, hệ điều hành và thường cần dừng server hoặc công cụ riêng.

**Làm sao biết bản phục hồi đúng?** So số dòng từng bảng là chưa đủ (sửa một giá trị thì số dòng không đổi). Script so
thêm `CHECKSUM TABLE` của từng bảng và tên các thủ tục/hàm/trigger/view. Đã thử: sửa tên một sinh viên → báo "số dòng bằng
nhau nhưng NỘI DUNG khác"; xóa một dòng điểm → báo số dòng lệch.

## Demo để quay/chụp màn hình
`demo_phuc_hoi.bat` tự chạy 5 bước: (1) số dòng hiện tại → (2) sao lưu → (3) `DROP TABLE DIEM, DANGKY` và cho thấy
`SELECT` báo lỗi 1146 → (4) phục hồi + bảng đối chiếu `KHỚP` → (5) trigger và hàm vẫn chạy. Chụp màn hình sau mỗi bước.
