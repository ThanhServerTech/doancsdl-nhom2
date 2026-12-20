"""Sao lưu / phục hồi / đối chiếu CSDL bằng mysqldump (TV2).

Dùng qua các file bọc cho tiện:   backup.bat · restore.bat · demo_phuc_hoi.bat   (Linux/macOS: .sh)
Hoặc gọi trực tiếp từ thư mục gốc repo:

    python database/backup_restore/backup_restore.py backup                    # sao lưu DB trong .env
    python database/backup_restore/backup_restore.py restore                   # phục hồi từ bản MỚI NHẤT
    python database/backup_restore/backup_restore.py restore backups/xxx.sql   # phục hồi từ file chỉ định
    python database/backup_restore/backup_restore.py verify                    # đối chiếu DB hiện tại với bản mới nhất
    python database/backup_restore/backup_restore.py demo                      # demo "xóa bảng -> phục hồi"

Tùy chọn chung: --db TÊN (DB nguồn, mặc định lấy DB_NAME trong .env) · --thu-muc ĐƯỜNG_DẪN (mặc định backups/).
restore có thêm: --db-dich TÊN (phục hồi sang DB khác, để thử mà không đụng DB thật) · --yes (không hỏi lại).

Mỗi bản sao lưu là MỘT file dkhp_YYYYMMDD_HHMMSS.sql (dữ liệu + cấu trúc + SP/function/trigger). Cuối file,
script ghi thêm một dòng chú thích "-- DAU_VAN_TAY_JSON: {...}" (số dòng + CHECKSUM từng bảng, tên các đối tượng);
MySQL bỏ qua dòng này khi nạp. Sau khi phục hồi script đọc lại dòng đó để biết bản phục hồi có ĐÚNG không.

Không đưa mật khẩu lên dòng lệnh: truyền qua biến môi trường MYSQL_PWD cho tiến trình mysqldump/mysql.
Ghi file bằng --result-file (KHÔNG dùng dấu > : PowerShell trên Windows sẽ ghi UTF-16 làm hỏng tiếng Việt).
"""
import argparse
import glob
import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

import pymysql

if hasattr(sys.stdout, "reconfigure"):                    # in được tiếng Việt trên console Windows
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from config.env import db_config  # noqa: E402

MAC_DINH_THU_MUC = ROOT / "backups"
DONG_DAU_VAN_TAY = "-- DAU_VAN_TAY_JSON: "


# ---------------------------------------------------------------- tiện ích
def loi(thong_bao, ma=1):
    print(f"LỖI: {thong_bao}", file=sys.stderr)
    sys.exit(ma)


def tim_cong_cu(ten):
    """Tìm mysqldump / mysql: trong PATH, bản MariaDB tương ứng, rồi các thư mục cài đặt quen thuộc của Windows."""
    for cand in (ten, {"mysqldump": "mariadb-dump", "mysql": "mariadb"}[ten]):
        p = shutil.which(cand)
        if p:
            return p
    if os.name == "nt":
        mau = [r"C:\Program Files\MySQL\MySQL Server *\bin", r"C:\Program Files (x86)\MySQL\MySQL Server *\bin",
               r"C:\Program Files\MariaDB *\bin", r"C:\xampp\mysql\bin", r"C:\laragon\bin\mysql\*\bin",
               r"C:\wamp64\bin\mysql\*\bin"]
        for m in mau:
            for thu_muc in sorted(glob.glob(m), reverse=True):
                exe = Path(thu_muc) / f"{ten}.exe"
                if exe.exists():
                    return str(exe)
    loi(f"không tìm thấy '{ten}'. Hãy thêm thư mục bin của MySQL vào PATH "
        r"(thường là C:\Program Files\MySQL\MySQL Server 8.0\bin) rồi mở lại cửa sổ lệnh.")


def tham_so_ket_noi(cfg):
    return ["--host", cfg["host"], "--port", str(cfg["port"]), "--user", cfg["user"], "--protocol=TCP"]


def tuy_chon_gtid(mysqldump):
    """MySQL 8 bật GTID: mysqldump mặc định ghi SET @@GLOBAL.GTID_PURGED, nạp lại vào CHÍNH máy chủ đó sẽ lỗi 3546.
    Với mysqldump của MySQL thêm --set-gtid-purged=OFF; mysqldump của MariaDB không có tùy chọn này nên bỏ qua."""
    try:
        ban = subprocess.run([mysqldump, "--version"], capture_output=True, text=True, errors="replace").stdout
    except OSError:
        return []
    return [] if "mariadb" in ban.lower() else ["--set-gtid-purged=OFF"]


def la_dong_gtid_purged(dong):
    return dong.lstrip().upper().startswith(b"SET @@GLOBAL.GTID_PURGED")


def doc_bo_gtid_purged(file_sql):
    """Phát từng dòng của file .sql nhưng BỎ câu SET @@GLOBAL.GTID_PURGED (có thể kéo dài nhiều dòng tới dấu ';').
    Nhờ vậy cả bản sao lưu tạo bằng mysqldump mặc định cũng nạp lại được vào cùng máy chủ."""
    dang_bo = False
    with open(file_sql, "rb") as f:
        for dong in f:
            if dang_bo or la_dong_gtid_purged(dong):
                dang_bo = not dong.rstrip().endswith(b";")
                continue
            yield dong


def moi_truong(cfg):
    env = dict(os.environ)
    env["MYSQL_PWD"] = cfg["password"]
    return env


def ket_noi(cfg, db=None):
    c = {k: cfg[k] for k in ("host", "port", "user", "password")}
    return pymysql.connect(**c, database=db, charset="utf8mb4", autocommit=True)


def thu_muc_sao_luu(args):
    d = Path(args.thu_muc) if args.thu_muc else MAC_DINH_THU_MUC
    d.mkdir(parents=True, exist_ok=True)
    return d


def ban_moi_nhat(thu_muc, db):
    ds = sorted(thu_muc.glob(f"{db}_*.sql"))
    return ds[-1] if ds else None


def kich_thuoc(p):
    n = Path(p).stat().st_size
    return f"{n / 1024:.0f} KB" if n < 1024 * 1024 else f"{n / 1024 / 1024:.1f} MB"


# ---------------------------------------------------------------- "dấu vân tay" của một database
def chup_dau_van_tay(cfg, db):
    """Số dòng + CHECKSUM từng bảng và tên các đối tượng (SP, function, trigger, view)."""
    conn = ket_noi(cfg, db)
    cur = conn.cursor()
    cur.execute("SELECT TABLE_NAME FROM information_schema.TABLES WHERE TABLE_SCHEMA=%s AND TABLE_TYPE='BASE TABLE' "
                "ORDER BY TABLE_NAME", (db,))
    bang = {}
    for (ten,) in cur.fetchall():
        cur.execute(f"SELECT COUNT(*) FROM `{ten}`")
        so_dong = cur.fetchone()[0]
        cur.execute(f"CHECKSUM TABLE `{ten}`")
        checksum = cur.fetchone()[1]
        bang[ten.upper()] = {"so_dong": so_dong, "checksum": checksum}   # Windows lưu tên bảng chữ thường: chuẩn hóa
    cur.execute("SELECT ROUTINE_TYPE, ROUTINE_NAME FROM information_schema.ROUTINES WHERE ROUTINE_SCHEMA=%s "
                "ORDER BY 1,2", (db,))
    routines = [f"{t} {n}" for t, n in cur.fetchall()]
    cur.execute("SELECT TRIGGER_NAME FROM information_schema.TRIGGERS WHERE TRIGGER_SCHEMA=%s ORDER BY 1", (db,))
    triggers = [r[0] for r in cur.fetchall()]
    cur.execute("SELECT TABLE_NAME FROM information_schema.VIEWS WHERE TABLE_SCHEMA=%s ORDER BY 1", (db,))
    views = [r[0] for r in cur.fetchall()]
    conn.close()
    return {"thoi_diem": datetime.now().isoformat(timespec="seconds"), "bang": bang,
            "routines": routines, "triggers": triggers, "views": views}


def ghi_dau_van_tay(file_sql, dau_van_tay):
    with open(file_sql, "ab") as f:                       # json ascii-only: không lo lỗi mã hóa
        f.write(("\n" + DONG_DAU_VAN_TAY + json.dumps(dau_van_tay, ensure_ascii=True) + "\n").encode("ascii"))


def doc_dau_van_tay(file_sql):
    """Đọc dòng dấu vân tay ở cuối file (chỉ đọc phần đuôi nên file lớn vẫn nhanh). None nếu không có."""
    with open(file_sql, "rb") as f:
        f.seek(0, os.SEEK_END)
        kich = f.tell()
        f.seek(max(0, kich - 1024 * 1024))
        duoi = f.read().decode("utf-8", errors="replace")
    for dong in reversed(duoi.splitlines()):
        if dong.startswith(DONG_DAU_VAN_TAY):
            return json.loads(dong[len(DONG_DAU_VAN_TAY):])
    return None


def so_sanh(mau, thuc):
    """Trả về danh sách điểm khác nhau giữa dấu vân tay lúc sao lưu (mau) và DB hiện tại (thuc)."""
    khac = []
    for ten, m in mau["bang"].items():
        t = thuc["bang"].get(ten)
        if t is None:
            khac.append(f"thiếu bảng {ten}")
        elif t["so_dong"] != m["so_dong"]:
            khac.append(f"bảng {ten}: số dòng {m['so_dong']} → {t['so_dong']}")
        elif t["checksum"] != m["checksum"]:
            khac.append(f"bảng {ten}: số dòng bằng nhau ({m['so_dong']}) nhưng NỘI DUNG khác (CHECKSUM)")
    for ten in thuc["bang"]:
        if ten not in mau["bang"]:
            khac.append(f"thừa bảng {ten}")
    for nhom, nhan in (("routines", "thủ tục/hàm"), ("triggers", "trigger"), ("views", "view")):
        thieu = sorted(set(mau[nhom]) - set(thuc[nhom]))
        thua = sorted(set(thuc[nhom]) - set(mau[nhom]))
        if thieu:
            khac.append(f"thiếu {nhan}: {', '.join(thieu)}")
        if thua:
            khac.append(f"thừa {nhan}: {', '.join(thua)}")
    return khac


def in_bang_doi_chieu(mau, thuc):
    print(f"  {'Bảng':<14}{'Lúc sao lưu':>14}{'Hiện tại':>12}   Kết quả")
    for ten, m in mau["bang"].items():
        t = thuc["bang"].get(ten)
        if t is None:
            print(f"  {ten:<14}{m['so_dong']:>14}{'(không có)':>12}   KHÁC")
            continue
        ok = t["so_dong"] == m["so_dong"] and t["checksum"] == m["checksum"]
        print(f"  {ten:<14}{m['so_dong']:>14}{t['so_dong']:>12}   {'khớp' if ok else 'KHÁC'}")
    print(f"  Thủ tục/hàm: {len(mau['routines'])} → {len(thuc['routines'])} | "
          f"trigger: {len(mau['triggers'])} → {len(thuc['triggers'])} | view: {len(mau['views'])} → {len(thuc['views'])}")


# ---------------------------------------------------------------- sao lưu
def sao_luu(args, im=False):
    cfg = db_config()
    db = args.db or cfg["database"]
    thu_muc = thu_muc_sao_luu(args)
    file_sql = thu_muc / f"{db}_{datetime.now():%Y%m%d_%H%M%S}.sql"
    mysqldump = tim_cong_cu("mysqldump")
    lenh = [mysqldump, *tham_so_ket_noi(cfg), *tuy_chon_gtid(mysqldump),
            "--single-transaction",            # InnoDB: đọc từ một ảnh chụp nhất quán, KHÔNG khóa bảng khi đang dump
            "--routines", "--triggers",       # mặc định mysqldump bỏ SP/function; trigger thì có nhưng ghi rõ cho chắc
            "--events",
            "--default-character-set=utf8mb4",
            f"--result-file={file_sql}", db]
    if not im:
        print(f"Đang sao lưu database '{db}' ...")
    kq = subprocess.run(lenh, env=moi_truong(cfg), capture_output=True, text=True, encoding="utf-8", errors="replace")
    if kq.returncode != 0:
        file_sql.unlink(missing_ok=True)
        loi(f"mysqldump thất bại:\n{kq.stderr.strip()}")
    dau_van_tay = chup_dau_van_tay(cfg, db)
    ghi_dau_van_tay(file_sql, dau_van_tay)
    if not im:
        tong = sum(b["so_dong"] for b in dau_van_tay["bang"].values())
        print(f"Xong: {file_sql}  ({kich_thuoc(file_sql)})")
        print(f"  {len(dau_van_tay['bang'])} bảng, {tong:,} dòng, {len(dau_van_tay['routines'])} thủ tục/hàm, "
              f"{len(dau_van_tay['triggers'])} trigger, {len(dau_van_tay['views'])} view.")
        print("  Lưu ý: bản sao lưu KHÔNG chứa tài khoản/role (nằm ngoài database); phục hồi xong chạy lại file 09.")
    return file_sql


# ---------------------------------------------------------------- phục hồi
def phuc_hoi(args, im=False):
    cfg = db_config()
    db_nguon = args.db or cfg["database"]
    thu_muc = thu_muc_sao_luu(args)
    file_sql = Path(args.file) if args.file else ban_moi_nhat(thu_muc, db_nguon)
    if not file_sql or not file_sql.exists():
        loi(f"không tìm thấy bản sao lưu của '{db_nguon}' trong {thu_muc}. Chạy backup trước.")
    dich = args.db_dich or db_nguon
    if not args.yes:
        print(f"CẢNH BÁO: sẽ XÓA toàn bộ database '{dich}' rồi nạp lại từ\n  {file_sql}")
        if not sys.stdin.isatty():
            loi("không có người dùng xác nhận (chạy với --yes nếu chắc chắn).")
        if input("Gõ 'dong y' để tiếp tục: ").strip().lower() != "dong y":
            loi("đã hủy, chưa thay đổi gì.", 2)
    conn = ket_noi(cfg)
    cur = conn.cursor()
    cur.execute(f"DROP DATABASE IF EXISTS `{dich}`")
    cur.execute(f"CREATE DATABASE `{dich}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
    conn.close()
    print(f"Đang phục hồi vào '{dich}' ...")
    lenh = [tim_cong_cu("mysql"), *tham_so_ket_noi(cfg), "--default-character-set=utf8mb4", dich]
    with tempfile.TemporaryFile() as loi_ra:                     # file tạm để stderr không bao giờ làm nghẽn ống
        tien_trinh = subprocess.Popen(lenh, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=loi_ra,
                                      env=moi_truong(cfg))
        try:
            for dong in doc_bo_gtid_purged(file_sql):
                tien_trinh.stdin.write(dong)
            tien_trinh.stdin.close()
        except BrokenPipeError:                                   # mysql dừng sớm vì lỗi: lấy thông báo bên dưới
            pass
        ma = tien_trinh.wait()
        loi_ra.seek(0)
        thong_bao = loi_ra.read().decode("utf-8", errors="replace").strip()
    if ma != 0:
        loi(f"mysql thất bại khi nạp file:\n{thong_bao}")
    print("Nạp xong. Đối chiếu với dấu vân tay lúc sao lưu:")
    return doi_chieu(cfg, dich, file_sql)


# ---------------------------------------------------------------- đối chiếu
def doi_chieu(cfg, db, file_sql):
    mau = doc_dau_van_tay(file_sql)
    if mau is None:
        print("  (file này không có dòng DAU_VAN_TAY_JSON nên không đối chiếu được; chỉ nạp dữ liệu)")
        return True
    thuc = chup_dau_van_tay(cfg, db)
    khac = so_sanh(mau, thuc)
    in_bang_doi_chieu(mau, thuc)
    if khac:
        print("KẾT LUẬN: KHÔNG KHỚP")
        for k in khac:
            print("  -", k)
        return False
    print("KẾT LUẬN: KHỚP - mọi bảng đúng số dòng và đúng nội dung, đủ thủ tục/hàm/trigger.")
    return True


def kiem_tra(args):
    cfg = db_config()
    db = args.db_dich or args.db or cfg["database"]
    file_sql = Path(args.file) if args.file else ban_moi_nhat(thu_muc_sao_luu(args), args.db or cfg["database"])
    if not file_sql:
        loi("chưa có bản sao lưu nào để đối chiếu.")
    print(f"Đối chiếu database '{db}' với {file_sql.name}:")
    return doi_chieu(cfg, db, file_sql)


# ---------------------------------------------------------------- demo
def demo(args):
    cfg = db_config()
    db = args.db or cfg["database"]
    print("=" * 66)
    print(f"DEMO: xóa bảng rồi phục hồi (database '{db}')")
    print("=" * 66)
    if not args.yes:
        if not sys.stdin.isatty() or input("Demo sẽ xóa tạm 2 bảng DIEM, DANGKY (rồi phục hồi). Gõ 'dong y': ").strip().lower() != "dong y":
            loi("đã hủy, chưa thay đổi gì.", 2)

    print("\n[1/5] Số dòng hiện tại:")
    conn = ket_noi(cfg, db)
    cur = conn.cursor()
    for b in ("SINHVIEN", "DANGKY", "DIEM"):
        cur.execute(f"SELECT COUNT(*) FROM `{b}`")
        print(f"      {b:<10}{cur.fetchone()[0]:>8} dòng")

    print("\n[2/5] Sao lưu:")
    file_sql = sao_luu(args)

    print("\n[3/5] SỰ CỐ: xóa bảng DIEM và DANGKY (mô phỏng người dùng xóa nhầm):")
    cur.execute("SET foreign_key_checks = 0")
    cur.execute("DROP TABLE DIEM")
    cur.execute("DROP TABLE DANGKY")
    cur.execute("SET foreign_key_checks = 1")
    try:
        cur.execute("SELECT COUNT(*) FROM DANGKY")
    except pymysql.MySQLError as e:
        print(f"      SELECT COUNT(*) FROM DANGKY  ->  lỗi {e.args[0]}: {e.args[1]}")
    conn.close()

    print("\n[4/5] Phục hồi từ bản sao lưu:")
    args.file, args.db_dich, args.yes = str(file_sql), None, True
    ok = phuc_hoi(args)

    print("\n[5/5] Kiểm tra trigger và thủ tục vẫn hoạt động sau phục hồi:")
    conn = ket_noi(cfg, db)
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM information_schema.TRIGGERS WHERE TRIGGER_SCHEMA=%s", (db,))
    print(f"      Số trigger: {cur.fetchone()[0]}")
    cur.execute("SELECT fn_TinhGPA('SV001')")
    print(f"      fn_TinhGPA('SV001') = {cur.fetchone()[0]}")
    conn.close()
    print("\nDEMO", "THÀNH CÔNG: dữ liệu trở lại đúng như trước khi xóa." if ok else "THẤT BẠI: xem phần đối chiếu ở trên.")
    return ok


# ---------------------------------------------------------------- dòng lệnh
def main(argv=None):
    ap = argparse.ArgumentParser(description="Sao lưu / phục hồi CSDL đăng ký học phần",
                                 formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog="Ví dụ: python database/backup_restore/backup_restore.py backup")
    ap.add_argument("lenh", choices=["backup", "restore", "verify", "demo"])
    ap.add_argument("file", nargs="?", help="file .sql (restore/verify); bỏ trống = bản mới nhất")
    ap.add_argument("--db", help="database nguồn (mặc định DB_NAME trong .env)")
    ap.add_argument("--db-dich", help="restore/verify: database đích (mặc định = database nguồn)")
    ap.add_argument("--thu-muc", help="thư mục chứa bản sao lưu (mặc định backups/)")
    ap.add_argument("--yes", action="store_true", help="không hỏi xác nhận")
    args = ap.parse_args(argv)
    ok = {"backup": lambda: sao_luu(args) is not None, "restore": lambda: phuc_hoi(args),
          "verify": lambda: kiem_tra(args), "demo": lambda: demo(args)}[args.lenh]()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
