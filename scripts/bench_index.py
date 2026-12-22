"""Đo hiệu quả index bằng EXPLAIN + thời gian chạy, trước và sau khi áp dụng database/08_indexes.sql (TV2).

Chạy từ thư mục gốc repo:
    python scripts/bench_index.py                    # cỡ mặc định: 100.000 sinh viên, ~500.000 đăng ký
    python scripts/bench_index.py --sv 20000         # nhỏ hơn cho nhanh (EXPLAIN vẫn thấy khác biệt)
    python scripts/bench_index.py --keep             # giữ lại DB dkhp_bench để tự thử thêm

Cách làm (không đụng vào DB thật `dkhp`):
  1. Tạo DB riêng `dkhp_bench` chỉ gồm 12 bảng của 01_schema.sql (KHÔNG có trigger/SP để nạp nhanh).
  2. Sinh dữ liệu lớn có seed cố định -> kết quả lặp lại được.
  3. Đo các truy vấn của hệ thống khi CHƯA có index, rồi chạy đúng file 08_indexes.sql, rồi đo lại.
  4. Ghi docs/EXPLAIN_INDEX.md (số liệu của chính máy bạn) để đưa vào báo cáo.
Số liệu thay đổi theo máy và theo MySQL/MariaDB; hãy chạy lại trên máy bạn và dùng số của bạn.
"""
import argparse
import os
import platform
import random
import re
import statistics
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

import pymysql
import pymysql.cursors

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from config.env import db_config      # noqa: E402
from build_db import split_statements  # noqa: E402

SQL_DIR = ROOT / "database"
BENCH_DB = "dkhp_bench"
OUT_MD = ROOT / "docs" / "EXPLAIN_INDEX.md"

# Index đã thử nhưng KHÔNG đưa vào 08_indexes.sql (script vẫn đo để có số liệu giải thích trong báo cáo)
UNG_VIEN_LOAI = [
    ("idx_lichhoc_phong_thu", "LICHHOC", "(MaPhong, Thu)", "Q4"),
    ("idx_lhp_gv_hk", "LOPHOCPHAN", "(MaGV, MaHK)", "Q5"),
]

HO = ["Nguyễn", "Trần", "Lê", "Phạm", "Hoàng", "Huỳnh", "Phan", "Vũ", "Võ", "Đặng",
      "Bùi", "Đỗ", "Hồ", "Ngô", "Dương", "Lý", "Đinh", "Trịnh", "Mai", "Lương"]
DEM = ["Văn", "Thị", "Hữu", "Minh", "Quốc", "Thanh", "Ngọc", "Anh", "Đức", "Gia", "Xuân", "Thu"]
TEN = ["An", "Bình", "Cường", "Dũng", "Giang", "Hà", "Hải", "Hiếu", "Hoa", "Hùng", "Huy", "Khánh",
       "Lan", "Linh", "Long", "Mai", "Nam", "Nga", "Phúc", "Phương", "Quân", "Quang", "Sơn", "Thảo",
       "Thắng", "Thành", "Trang", "Tuấn", "Tú", "Việt", "Vinh", "Yến", "Bảo", "Châu", "Dương", "Đạt",
       "Hạnh", "Hương", "Khoa", "Kiên", "Lâm", "Loan", "Minh", "Nhung", "Oanh", "Phong", "Quyên",
       "Sang", "Tâm", "Thủy", "Trung", "Trí", "Uyên", "Vân", "Xuân", "Ý", "Anh", "Duy", "Hưng", "Lộc"]


# ---------------------------------------------------------------- kết nối / tiện ích
def connect(db=None):
    cfg = db_config()
    cfg.pop("database")
    return pymysql.connect(**cfg, database=db, charset="utf8mb4", autocommit=True,
                           cursorclass=pymysql.cursors.DictCursor, local_infile=False)


def chay_file(cur, path, thay_ten_db=True):
    text = Path(path).read_text(encoding="utf-8")
    if thay_ten_db:
        text = re.sub(r"\bdkhp\b", BENCH_DB, text)
    for stmt in split_statements(text):
        cur.execute(stmt)


def chen(cur, sql, rows, chunk=10000):
    for i in range(0, len(rows), chunk):
        cur.executemany(sql, rows[i:i + chunk])


def mo_ta_may(cur):
    """Mô tả rõ máy đo: loại + phiên bản máy chủ CSDL, hệ điều hành, số luồng CPU, phiên bản Python.
    (VERSION() một mình chỉ cho ra số như '8.0.36' hay '26.10.0', không biết là MySQL hay MariaDB.)"""
    cur.execute("SELECT VERSION() AS v, @@version_comment AS c, @@version_compile_os AS os")
    r = cur.fetchone()
    may_chu = f"{r['c']} {r['v']}".strip()
    return (f"máy chủ CSDL {may_chu} (biên dịch cho {r['os']}); hệ điều hành {platform.platform()}; "
            f"{os.cpu_count()} luồng CPU; Python {platform.python_version()}")


# ---------------------------------------------------------------- sinh dữ liệu
def sinh_du_lieu(cur, n_sv, so_dk_moi_sv):
    rnd = random.Random(2026)
    t0 = time.time()
    cur.execute("SET foreign_key_checks = 0")
    cur.execute("SET unique_checks = 0")

    khoa = [(f"K{i:02d}", f"Khoa số {i:02d}") for i in range(1, 11)]
    chen(cur, "INSERT INTO KHOA (MaKhoa, TenKhoa) VALUES (%s,%s)", khoa)
    ma_khoa = [k[0] for k in khoa]

    hocky = []
    for nam in (2023, 2024, 2025, 2026):
        for so in (1, 2):
            bat_dau = datetime(nam, 8 if so == 1 else 1, 1) + (timedelta(days=0) if so == 1 else timedelta(days=365))
            hocky.append((f"{nam}-{so}", f"{nam}-{nam + 1}", so, bat_dau, bat_dau + timedelta(days=14), 24))
    chen(cur, "INSERT INTO HOCKY (MaHK, NamHoc, HocKySo, NgayBatDauDK, NgayKetThucDK, TinChiToiDa) "
              "VALUES (%s,%s,%s,%s,%s,%s)", hocky)

    gv = [(f"GV{i:04d}", f"Giảng viên {i}", f"gv{i}@bench.vn", rnd.choice(ma_khoa)) for i in range(1, 301)]
    chen(cur, "INSERT INTO GIANGVIEN (MaGV, HoTen, Email, MaKhoa) VALUES (%s,%s,%s,%s)", gv)
    mon = [(f"M{i:03d}", f"Môn học {i}", 3, "0.40", rnd.choice(ma_khoa)) for i in range(1, 201)]
    chen(cur, "INSERT INTO MONHOC (MaMon, TenMon, SoTinChi, TyLeQuaTrinh, MaKhoa) VALUES (%s,%s,%s,%s,%s)", mon)
    phong = [(f"P{i:03d}", rnd.choice((40, 60, 80, 120))) for i in range(1, 101)]
    chen(cur, "INSERT INTO PHONGHOC (MaPhong, SucChua) VALUES (%s,%s)", phong)

    # --- lớp học phần: 375 lớp / học kỳ
    lop, nhom_dem = [], {}
    for hk in hocky:
        for _ in range(375):
            m = rnd.choice(mon)[0]
            n = nhom_dem.get((m, hk[0]), 0) + 1
            nhom_dem[(m, hk[0])] = n
            lop.append([f"{m}.{hk[0]}.{n:02d}", m, hk[0], rnd.choice(gv)[0], n])
    hk_cua_lop = {l[0]: l[2] for l in lop}
    bat_dau_hk = {h[0]: h[3] for h in hocky}

    # --- sinh viên
    sv = []
    for i in range(1, n_sv + 1):
        ten = f"{rnd.choice(HO)} {rnd.choice(DEM)} {rnd.choice(TEN)}"
        sv.append((f"SV{i:06d}", ten, f"sv{i}@bench.vn", rnd.randint(2020, 2026), rnd.choice(ma_khoa)))
    chen(cur, "INSERT INTO SINHVIEN (MaSV, HoTen, Email, NamNhapHoc, MaKhoa) VALUES (%s,%s,%s,%s,%s)", sv)

    # --- đăng ký (mỗi SV đăng ký so_dk_moi_sv lớp khác nhau) + phần dư để đo chi phí ghi
    ma_lop = [l[0] for l in lop]
    dangky, dem_lop = [], {}
    for s in sv:
        for ml in rnd.sample(ma_lop, so_dk_moi_sv):
            ngay = bat_dau_hk[hk_cua_lop[ml]] + timedelta(seconds=rnd.randint(0, 14 * 86400 - 1))
            dangky.append((s[0], ml, ngay))
            dem_lop[ml] = dem_lop.get(ml, 0) + 1
    for l in lop:
        c = dem_lop.get(l[0], 0)
        l += [c + 20, c]                                         # SiSoToiDa, SiSoHienTai
    chen(cur, "INSERT INTO LOPHOCPHAN (MaLop, MaMon, MaHK, MaGV, Nhom, SiSoToiDa, SiSoHienTai) "
              "VALUES (%s,%s,%s,%s,%s,%s,%s)", [tuple(l) for l in lop])
    chen(cur, "INSERT INTO DANGKY (MaSV, MaLop, NgayDangKy) VALUES (%s,%s,%s)", dangky)

    # --- điểm: 80% đăng ký của 6 học kỳ đầu (đã kết thúc)
    cu = {h[0] for h in hocky[:6]}
    diem = []
    for (msv, ml, _) in dangky:
        if hk_cua_lop[ml] in cu and rnd.random() < 0.8:
            qt, thi = round(rnd.uniform(0, 10), 2), round(rnd.uniform(0, 10), 2)
            diem.append((msv, ml, qt, thi, round(0.4 * qt + 0.6 * thi, 2)))
    chen(cur, "INSERT INTO DIEM (MaSV, MaLop, DiemQuaTrinh, DiemThi, DiemTongKet) VALUES (%s,%s,%s,%s,%s)", diem)

    # --- lịch học: 2 buổi / lớp, khác thứ
    lich = []
    for l in lop:
        t1, t2 = rnd.sample(range(2, 8), 2)
        for t in (t1, t2):
            lich.append((l[0], rnd.choice(phong)[0], t, rnd.randint(1, 9), 3))
    chen(cur, "INSERT INTO LICHHOC (MaLop, MaPhong, Thu, TietBatDau, SoTiet) VALUES (%s,%s,%s,%s,%s)", lich)

    cur.execute("SET unique_checks = 1")
    cur.execute("SET foreign_key_checks = 1")
    for b in ("KHOA", "HOCKY", "GIANGVIEN", "MONHOC", "PHONGHOC", "LOPHOCPHAN", "SINHVIEN", "DANGKY", "DIEM", "LICHHOC"):
        cur.execute(f"ANALYZE TABLE {b}")
        cur.fetchall()
    return {
        "SINHVIEN": len(sv), "LOPHOCPHAN": len(lop), "LICHHOC": len(lich), "DANGKY": len(dangky), "DIEM": len(diem),
        "mau": {
            "ten": sv[len(sv) // 3][1],
            "lop_diem": next(m for (_, m, *_r) in diem),
            "ngay": bat_dau_hk["2025-1"] + timedelta(days=3),
            "phong": "P050", "gv": "GV0123", "mon": "M050",
        },
        "thoi_gian_nap": time.time() - t0,
    }


# ---------------------------------------------------------------- truy vấn cần đo
def cac_truy_van(m):
    ten3 = " ".join(m["ten"].split()[:3])
    d0 = m["ngay"].replace(hour=0, minute=0, second=0, microsecond=0)
    d1 = d0 + timedelta(days=7)
    return [
        ("Q1", "Tìm sinh viên theo tên (tiền tố)", "idx_sinhvien_hoten",
         f"SELECT MaSV, HoTen FROM SINHVIEN WHERE HoTen LIKE '{ten3}%'"),
        ("Q2", "Bảng điểm của một lớp", "idx_diem_malop",
         f"SELECT MaSV, DiemQuaTrinh, DiemThi, DiemTongKet FROM DIEM WHERE MaLop = '{m['lop_diem']}'"),
        ("Q3", "Thống kê đăng ký theo ngày trong 1 tuần", "idx_dangky_ngay",
         f"SELECT DATE(NgayDangKy) AS ngay, COUNT(*) AS so_dk FROM DANGKY "
         f"WHERE NgayDangKy >= '{d0:%Y-%m-%d %H:%M:%S}' AND NgayDangKy < '{d1:%Y-%m-%d %H:%M:%S}' GROUP BY DATE(NgayDangKy)"),
        ("Q4", "Kiểm tra trùng phòng (truy vấn trong sp_KiemTraLichHoc)", "(thử, không giữ)",
         f"SELECT lh.MaLop FROM LICHHOC lh JOIN LOPHOCPHAN l ON l.MaLop = lh.MaLop "
         f"WHERE lh.MaPhong = '{m['phong']}' AND l.MaHK = '2025-1' AND lh.Thu = 3 "
         f"AND 2 < lh.TietBatDau + lh.SoTiet AND lh.TietBatDau < 2 + 3"),
        ("Q5", "Các lớp của một giảng viên trong một học kỳ", "(thử, không giữ)",
         f"SELECT MaLop, MaMon FROM LOPHOCPHAN WHERE MaGV = '{m['gv']}' AND MaHK = '2025-1'"),
        ("Q6", "Lớp của một môn trong một học kỳ (đối chứng: đã có index sẵn)", "(không tạo thêm)",
         f"SELECT MaLop, Nhom FROM LOPHOCPHAN WHERE MaMon = '{m['mon']}' AND MaHK = '2025-1'"),
    ]


def explain(cur, sql):
    """EXPLAIN một truy vấn; tên cột đổi hết về chữ thường vì một số bản MySQL trả 'ROWS'/'EXTRA' thay vì 'rows'/'Extra'."""
    cur.execute("EXPLAIN " + sql)
    return [{str(k).lower(): v for k, v in r.items()} for r in cur.fetchall()]


def explain_doc_duoc(ket_qua):
    """True nếu ít nhất một truy vấn có cột rows > 0. Toàn 0 nghĩa là script đọc sai tên cột EXPLAIN."""
    return any(int(r.get("rows") or 0) > 0 for q in ket_qua.values() for r in q["explain"])


def do_thoi_gian(cur, sql, lan):
    mau = []
    for i in range(lan + 1):
        t = time.perf_counter()
        cur.execute(sql)
        cur.fetchall()
        mau.append((time.perf_counter() - t) * 1000)
    return statistics.median(mau[1:])           # bỏ lần đầu (nạp cache)


def do_tat_ca(cur, truy_van, lan):
    kq = {}
    for ma, _mota, _idx, sql in truy_van:
        kq[ma] = {"explain": explain(cur, sql), "ms": do_thoi_gian(cur, sql, lan)}
    return kq


def do_chi_phi_ghi_nhieu_lan(cur, so_dong, lan=4):
    """Lặp do_chi_phi_ghi, bỏ lần đầu (nạp cache), lấy trung vị."""
    mau = [do_chi_phi_ghi(cur, so_dong)[0] for _ in range(lan + 1)]
    return statistics.median(mau[1:]), so_dong


def do_chi_phi_ghi(cur, so_dong):
    """Chèn thêm `so_dong` dòng DANGKY+DIEM mới trong một transaction rồi ROLLBACK; trả về giây."""
    cur.execute("SELECT MaSV FROM SINHVIEN ORDER BY MaSV LIMIT 1 OFFSET 7")
    cur.execute("SELECT MaLop FROM LOPHOCPHAN WHERE MaHK = '2026-2' LIMIT 1")
    lop = cur.fetchone()["MaLop"]
    cur.execute("SELECT s.MaSV FROM SINHVIEN s LEFT JOIN DANGKY d ON d.MaSV = s.MaSV AND d.MaLop = %s "
                "WHERE d.MaSV IS NULL LIMIT %s", (lop, so_dong))
    svs = [r["MaSV"] for r in cur.fetchall()]
    dk = [(s, lop, datetime(2027, 1, 1) + timedelta(seconds=i)) for i, s in enumerate(svs)]
    dm = [(s, lop, 5.0, 5.0, 5.0) for s in svs]
    cur.execute("SET autocommit = 0")
    t = time.perf_counter()
    cur.execute("SET foreign_key_checks = 0")
    chen(cur, "INSERT INTO DANGKY (MaSV, MaLop, NgayDangKy) VALUES (%s,%s,%s)", dk, 5000)
    chen(cur, "INSERT INTO DIEM (MaSV, MaLop, DiemQuaTrinh, DiemThi, DiemTongKet) VALUES (%s,%s,%s,%s,%s)", dm, 5000)
    giay = time.perf_counter() - t
    cur.execute("ROLLBACK")
    cur.execute("SET foreign_key_checks = 1")
    cur.execute("SET autocommit = 1")
    return giay, len(svs)


# ---------------------------------------------------------------- báo cáo
def dong_explain(rows):
    out = []
    for r in rows:
        out.append(f"| {r.get('table')} | {r.get('type')} | {r.get('key') or '(không)'} | {r.get('rows')} | {r.get('extra') or ''} |")
    return out


def viet_bao_cao(truy_van, truoc, sau, info, ghi, lan, phien_ban, idx_sql, loai):
    L = []
    L.append("# Đo hiệu quả index bằng EXPLAIN (TV2)")
    L.append("")
    L.append(f"*File này do `python scripts/bench_index.py` tự sinh ngày {datetime.now():%d/%m/%Y %H:%M}. "
             "Hãy chạy lại trên máy bạn và dùng số liệu của bạn trong báo cáo.*")
    L.append("")
    L.append("## Máy đo")
    L.append(f"- {phien_ban}")
    L.append("")
    L.append("## Dữ liệu thử")
    L.append(f"Database tạm `dkhp_bench` (chỉ có bảng, không trigger), nạp trong {info['thoi_gian_nap']:.0f} giây:")
    L.append("")
    L.append("| Bảng | Số dòng |")
    L.append("|---|---|")
    for b in ("SINHVIEN", "LOPHOCPHAN", "LICHHOC", "DANGKY", "DIEM"):
        L.append(f"| {b} | {info[b]:,} |")
    L.append("")
    L.append("InnoDB tự tạo index cho khóa ngoại và khóa duy nhất, nên chỉ những truy vấn **chưa có index phù hợp** "
             "mới đáng đo. Thời gian là trung vị của %d lần chạy (bỏ lần đầu nạp cache)." % lan)
    L.append("")
    L.append("## Index đã áp dụng (`database/08_indexes.sql`)")
    L.append("```sql")
    L.extend(idx_sql)
    L.append("```")
    L.append("")
    L.append("## Kết quả theo từng truy vấn")
    L.append("")
    L.append("| # | Truy vấn | Index | rows (EXPLAIN) trước → sau | thời gian trước → sau | nhanh hơn |")
    L.append("|---|---|---|---|---|---|")
    for ma, mota, idx, _ in truy_van:
        rt = sum(int(r.get("rows") or 0) for r in truoc[ma]["explain"])
        rs = sum(int(r.get("rows") or 0) for r in sau[ma]["explain"])
        tt, ts = truoc[ma]["ms"], sau[ma]["ms"]
        if idx.startswith("("):      # không có index mới trong 08: chênh lệch chỉ là nhiễu đo
            L.append(f"| {ma} | {mota} | {idx} | {rt:,} → {rs:,} | {tt:.2f} ms → {ts:.2f} ms | — (không đổi index) |")
        else:
            L.append(f"| {ma} | {mota} | `{idx}` | {rt:,} → {rs:,} | {tt:.2f} ms → {ts:.2f} ms | ×{tt / ts:.1f} |")
    L.append("")
    L.append("Q4, Q5 và Q6 không có index mới trong `08_indexes.sql`, nên hai cột trước/sau chỉ khác nhau do nhiễu đo. "
             "Q4 và Q5 được thử riêng ở mục \"Index đã thử nhưng không giữ\"; Q6 là đối chứng cho thấy truy vấn "
             "đã dùng index sẵn có.")
    L.append("")
    for ma, mota, idx, sql in truy_van:
        L.append(f"### {ma}. {mota}")
        L.append("```sql")
        L.append(sql)
        L.append("```")
        for nhan, d in (("Trước khi tạo index", truoc), ("Sau khi tạo index", sau)):
            L.append(f"**{nhan}** ({d[ma]['ms']:.2f} ms)")
            L.append("")
            L.append("| bảng | type | key | rows | Extra |")
            L.append("|---|---|---|---|---|")
            L.extend(dong_explain(d[ma]["explain"]))
            L.append("")
    L.append("## Index đã thử nhưng không giữ")
    L.append("")
    L.append("| Index | Truy vấn | rows trước → sau | thời gian trước → sau |")
    L.append("|---|---|---|---|")
    for ten, bang, cot, ma, mota, t_, s_ in loai:
        rt = sum(int(r.get("rows") or 0) for r in t_["explain"])
        rs = sum(int(r.get("rows") or 0) for r in s_["explain"])
        L.append(f"| `{ten}` ON {bang} {cot} | {ma}: {mota} | {rt:,} → {rs:,} | {t_['ms']:.3f} ms → {s_['ms']:.3f} ms |")
    L.append("")
    L.append("Số dòng EXPLAIN phải duyệt có giảm, nhưng mỗi phòng/giảng viên chỉ có vài chục dòng nên thời gian thực "
             "gần như không đổi: index chỉ làm tốn thêm chi phí ghi. Cân nhắc lại khi bảng LICHHOC/LOPHOCPHAN lớn "
             "hơn hàng trăm lần. Lưu ý: tạo index có cột đầu trùng cột khóa ngoại sẽ khiến InnoDB tự xóa index khóa "
             "ngoại tự sinh (vd `fk_lichhoc_phong`), vì index mới đã đủ để ràng buộc khóa ngoại.")
    L.append("")
    L.append("## Chi phí ghi (đánh đổi của index)")
    L.append(f"Chèn thêm {ghi['dong']:,} dòng DANGKY + {ghi['dong']:,} dòng DIEM (rồi ROLLBACK): "
             f"**{ghi['truoc']:.2f} s** khi chưa có index → **{ghi['sau']:.2f} s** sau khi tạo index "
             f"(×{ghi['sau'] / ghi['truoc']:.2f}; trung vị 4 lần, chịu nhiễu của bộ nhớ đệm). Mỗi index thêm làm INSERT/UPDATE/DELETE phải cập nhật thêm "
             "một cây B+, nên chỉ tạo index cho truy vấn thực sự chạy nhiều.")
    L.append("")
    OUT_MD.parent.mkdir(exist_ok=True)
    OUT_MD.write_text("\n".join(L) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sv", type=int, default=100000, help="số sinh viên (mặc định 100000)")
    ap.add_argument("--dk-moi-sv", type=int, default=5, help="số lớp mỗi sinh viên đăng ký (mặc định 5)")
    ap.add_argument("--repeat", type=int, default=7, help="số lần chạy mỗi truy vấn khi đo thời gian")
    ap.add_argument("--keep", action="store_true", help="không xóa dkhp_bench sau khi đo")
    ap.add_argument("--debug-explain", action="store_true", help="in kết quả EXPLAIN thô của truy vấn đầu tiên rồi thoát")
    args = ap.parse_args()

    conn = connect()
    cur = conn.cursor()
    phien_ban = mo_ta_may(cur)
    print(f"Máy đo: {phien_ban}")
    cur.execute(f"DROP DATABASE IF EXISTS {BENCH_DB}")
    chay_file(cur, SQL_DIR / "01_schema.sql")
    cur.execute(f"USE {BENCH_DB}")
    print(f"Đang sinh dữ liệu ({args.sv:,} sinh viên x {args.dk_moi_sv} đăng ký)...")
    info = sinh_du_lieu(cur, args.sv, args.dk_moi_sv)
    print(f"  nạp xong sau {info['thoi_gian_nap']:.0f}s: " +
          ", ".join(f"{k}={info[k]:,}" for k in ("SINHVIEN", "LOPHOCPHAN", "LICHHOC", "DANGKY", "DIEM")))
    tv = cac_truy_van(info["mau"])
    if args.debug_explain:
        cur.execute("EXPLAIN " + tv[0][3])
        print("Cột:", [d[0] for d in cur.description])
        print("Hàng:", cur.fetchall())
        cur.execute(f"DROP DATABASE IF EXISTS {BENCH_DB}")
        return

    print("Đo TRƯỚC khi tạo index...")
    truoc = do_tat_ca(cur, tv, args.repeat)
    if not explain_doc_duoc(truoc):
        sys.exit("LỖI: cột 'rows' của EXPLAIN toàn trống/0, script đọc sai tên cột trên máy chủ này. "
                 "Chưa ghi docs/EXPLAIN_INDEX.md để tránh ghi số sai. Chạy: python scripts/bench_index.py --debug-explain và gửi kết quả.")
    g_truoc, so_dong = do_chi_phi_ghi_nhieu_lan(cur, 30000)

    idx_text = (SQL_DIR / "08_indexes.sql").read_text(encoding="utf-8")
    idx_sql = [s for s in split_statements(idx_text) if s.upper().startswith("CREATE INDEX")]
    print("Áp dụng database/08_indexes.sql ...")
    chay_file(cur, SQL_DIR / "08_indexes.sql")
    for b in ("SINHVIEN", "LOPHOCPHAN", "LICHHOC", "DANGKY", "DIEM"):
        cur.execute(f"ANALYZE TABLE {b}")
        cur.fetchall()

    print("Đo SAU khi tạo index...")
    sau = do_tat_ca(cur, tv, args.repeat)
    g_sau, _ = do_chi_phi_ghi_nhieu_lan(cur, 30000)

    ghi = {"truoc": g_truoc, "sau": g_sau, "dong": so_dong}

    print("Đo thêm các index đã thử nhưng không giữ...")
    loai = []
    for ten, bang, cot, ma in UNG_VIEN_LOAI:
        truy_van_ma = next(q for q in tv if q[0] == ma)
        truoc_l = do_tat_ca(cur, [truy_van_ma], args.repeat)[ma]
        cur.execute(f"CREATE INDEX {ten} ON {bang} {cot}")
        cur.execute(f"ANALYZE TABLE {bang}")
        cur.fetchall()
        sau_l = do_tat_ca(cur, [truy_van_ma], args.repeat)[ma]
        try:
            cur.execute(f"DROP INDEX {ten} ON {bang}")
        except pymysql.MySQLError as e:
            if e.args[0] != 1553:               # "needed in a foreign key constraint"
                raise
            # InnoDB đã tự xóa index khóa ngoại cũ khi ta tạo index ghép; trả lại index một cột
            cot_dau = cot.strip("()").split(",")[0].strip()
            cur.execute(f"ALTER TABLE {bang} DROP INDEX {ten}, ADD INDEX fk_khoi_phuc_{cot_dau.lower()} ({cot_dau})")
        loai.append((ten, bang, cot, ma, truy_van_ma[1], truoc_l, sau_l))
    viet_bao_cao(tv, truoc, sau, info, ghi, args.repeat, phien_ban, idx_sql, loai)

    print("\n{:<4}{:<62}{:>22}{:>24}".format("#", "Truy vấn", "rows trước→sau", "ms trước→sau"))
    for ma, mota, idx, _ in tv:
        rt = sum(int(r.get("rows") or 0) for r in truoc[ma]["explain"])
        rs = sum(int(r.get("rows") or 0) for r in sau[ma]["explain"])
        print("{:<4}{:<62}{:>22}{:>24}".format(ma, mota[:60], f"{rt:,}→{rs:,}",
                                              f"{truoc[ma]['ms']:.2f}→{sau[ma]['ms']:.2f}"))
    print(f"\nChi phí ghi (30.000 DANGKY+DIEM): {g_truoc:.2f}s → {g_sau:.2f}s")
    print(f"Đã ghi {OUT_MD.relative_to(ROOT)}")
    if not args.keep:
        cur.execute(f"DROP DATABASE IF EXISTS {BENCH_DB}")


if __name__ == "__main__":
    main()
