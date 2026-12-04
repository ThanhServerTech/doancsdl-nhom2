# Cách làm việc nhóm với Git + GitHub Desktop

## 0. Nguyên tắc (đọc 1 phút)

1. **Mỗi người sở hữu file riêng** → gần như không bao giờ bị xung đột khi ghép bài:

   | Người | File sở hữu |
   |---|---|
   | TV1 | `database/01_schema.sql`, `04_procedures_core.sql`, `docs/ERD*`, `docs/CHUAN_HOA_3NF.md`, `config/`, khung dự án; `fn_TinhGPA` + `fn_QuyDoiDiem4` (trong `03`) và 3 SP mẫu `sp_ThemSinhVien/SuaSinhVien/XoaSinhVien` (trong `05`) |
   | TV2 | `database/06_triggers.sql`, `08_indexes.sql`, `09_roles_permissions.sql`, `database/backup_restore/` |
   | TV3 | `database/03_functions.sql` (trừ `fn_TinhGPA`, `fn_QuyDoiDiem4`), `05_procedures_crud.sql` (trừ 3 SP sinh viên mẫu của TV1), `02_seed_min.sql`, `scripts/seed_data.py`, `tests/` |
   | TV4 | `dangky/db.py`, `dangky/views.py`, `dangky/urls.py` (logic ứng dụng) |
   | TV5 | `database/07_views_reports.sql`, `dangky/templates/`, `docs/` báo cáo + slide |

   Cần sửa file của người khác? **Nhắn người đó** (hoặc mở Issue), đừng tự sửa.
2. **Không bao giờ commit thẳng vào `main`.** Mỗi việc một nhánh, xong thì mở Pull Request (PR). TV1 hoặc TV2 duyệt rồi mới gộp.
3. **Pull trước khi bắt đầu, push cuối buổi.** Commit nhỏ, thường xuyên.
4. **Không commit `.env`** (đã có trong `.gitignore`) và không commit mật khẩu.

## 1. Cài đặt lần đầu (mỗi người)

1. Cài: Git, **GitHub Desktop**, Python 3.10+, MySQL 8 (+ MySQL Workbench), VS Code.
2. GitHub Desktop → *File ▸ Clone repository* → chọn repo của nhóm → chọn thư mục → *Clone*.
3. Mở terminal ở thư mục repo (GitHub Desktop: *Repository ▸ Open in Command Prompt/Terminal*, hoặc *Open in Visual Studio Code*):
   ```
   python -m venv .venv
   .venv\Scripts\activate          (Windows)   |   source .venv/bin/activate   (Mac/Linux)
   pip install -r requirements.txt
   copy .env.example .env          (Mac/Linux: cp)   → mở .env, điền mật khẩu MySQL của bạn
   python scripts/build_db.py --reset
   python -m unittest discover -s tests -v
   python manage.py runserver      → mở http://127.0.0.1:8000
   ```
   Thấy test đạt và trang web hiện danh sách lớp là máy bạn đã sẵn sàng.

## 2. Quy trình mỗi việc (làm đúng thứ tự này)

| Bước | Trong GitHub Desktop | Ghi chú |
|---|---|---|
| 1. Cập nhật | Chọn nhánh `main` → **Fetch origin** → **Pull origin** | Luôn làm đầu tiên |
| 2. Tạo nhánh | *Branch ▸ New branch…* → tên dạng `tv2/trigger-lich-phong` | Dạng `tvX/mo-ta-ngan`, đặt từ `main` |
| 3. Làm việc | Sửa file của mình (VS Code…) | Sau mỗi lần sửa SQL: `python scripts/build_db.py --reset` rồi chạy test |
| 4. Commit | Tab *Changes* → tick file → ô *Summary*: `[TV2] trigger: chặn trùng phòng` → **Commit** | Một commit = một việc nhỏ, đã chạy được |
| 5. Đẩy lên | **Publish branch** (lần đầu) / **Push origin** | |
| 6. Mở PR | **Create Pull Request** (mở trang GitHub) → mô tả đã làm gì, đã test gì → chọn người duyệt | Người duyệt đọc code + chạy `build_db.py --reset` và test |
| 7. Gộp | Người duyệt bấm **Merge** → mọi người **Pull** về `main` | Xóa nhánh cũ |

**Mẫu tin nhắn commit:** `[TV3] function: fn_TongTinChi + test` · `[TV4] view: nút hủy đăng ký` · `[TV1] schema: thêm cột Nhom`.

## 3. Khi có xung đột (conflict)

GitHub Desktop sẽ báo "conflicted files" khi *Update from main* hoặc khi gộp. Mở file trong VS Code, giữ phần đúng giữa các dấu `<<<<<<<` `=======` `>>>>>>>`, xóa các dấu đó, lưu, rồi *Commit merge*. Chưa chắc thì nhắn TV1 – đừng chọn bừa vì có thể mất code của bạn khác. Cách tránh tốt nhất: đúng quy tắc sở hữu file ở mục 0.

## 4. Dùng Claude trong nhóm

GitHub Desktop chỉ là giao diện cho Git, Claude không "cắm" trực tiếp vào nó. Cách kết hợp thực tế:

- **File `CLAUDE.md` ở gốc repo** là bản mô tả dự án cho Claude (đề tài, quy tắc, ai làm file nào, lệnh chạy). Công cụ Claude chạy trên máy/trong thư mục repo sẽ tự đọc file này; nếu bạn chat với Claude trên web thì dán nội dung file đó vào đầu cuộc trò chuyện (kèm file SQL đang làm).
- **Mỗi người dùng Claude cho phần của mình**, rồi tự chạy `build_db.py --reset` + test. Code Claude viết **chưa đúng cho đến khi test đạt**; và bạn phải giải thích được từng dòng khi bảo vệ.
- **Mẫu lệnh hay dùng:**
  - "Đọc CLAUDE.md và `database/06_triggers.sql`. Tôi là TV2. Viết `trg_KiemTraLichPhongGV_Insert` theo TODO, giải thích từng dòng, rồi viết 3 ca test (đúng, trùng phòng, trùng giảng viên) vào `tests/`."
  - "Đọc đoạn lỗi này và file SQL của tôi, chỉ ra nguyên nhân, sửa tối thiểu."
  - "Review file này như người duyệt PR: tìm lỗi nghiệp vụ, race condition, vi phạm quy tắc trong CLAUDE.md."
- **Đừng để Claude sửa file của người khác** và đừng đưa mật khẩu/`.env` cho Claude.
- Nếu nhóm có người dùng được công cụ Claude chạy trong thư mục repo (có thể chạy lệnh, sửa file, tạo commit), vẫn theo đúng quy trình ở mục 2: nhánh riêng → PR → người duyệt.
