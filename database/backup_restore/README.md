# Sao lưu và phục hồi (TV2)

Việc cần làm: viết script (`backup.bat`/`backup.sh`, `restore.bat`/`restore.sh`) và quay/chụp demo "xóa bảng → phục hồi đúng trạng thái trước".

Lệnh nền để bắt đầu (điều chỉnh user, mật khẩu, đường dẫn):

```
# Sao lưu toàn bộ, kèm SP/function/trigger, trong một snapshot nhất quán
mysqldump -u root -p --single-transaction --routines --triggers --events dkhp > backups/dkhp_YYYYMMDD_HHMM.sql

# Phục hồi (xóa và tạo lại DB rỗng trước)
mysql -u root -p -e "DROP DATABASE IF EXISTS dkhp; CREATE DATABASE dkhp CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
mysql -u root -p dkhp < backups/dkhp_YYYYMMDD_HHMM.sql
```

Cần trả lời được khi bảo vệ: `--single-transaction` làm gì (với InnoDB), vì sao phải có `--routines --triggers`, sao lưu logic khác sao lưu vật lý thế nào, làm sao biết bản phục hồi đúng (so số dòng từng bảng trước/sau).
File `.sql` sao lưu nằm trong `backups/` và **không** được commit (đã có trong `.gitignore`).
