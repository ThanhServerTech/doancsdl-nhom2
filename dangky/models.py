"""Model ánh xạ các bảng CÓ SẴN trong MySQL (managed = False).

Sinh bằng:  python manage.py inspectdb > dangky/models.py   rồi sửa tay (xem ghi chú ở Diem).
QUY TẮC CỦA NHÓM: Django KHÔNG được tạo/sửa bảng (không chạy migrate cho app này).
  - ĐỌC dữ liệu: dùng ORM trên các model này (hoặc đọc từ VIEW của TV5).
  - GHI nghiệp vụ (đăng ký, hủy, nhập điểm...): gọi Stored Procedure qua dangky/db.py,
    KHÔNG dùng Model.objects.create()/save()/delete() cho DANGKY, DIEM, LOPHOCPHAN.
Sửa cấu trúc bảng = sửa database/01_schema.sql (TV1 duyệt) rồi chạy lại build_db.py.
"""
from django.db import models


class Dangky(models.Model):
    pk = models.CompositePrimaryKey('masv', 'malop')
    masv = models.ForeignKey('Sinhvien', models.DO_NOTHING, db_column='MaSV')
    malop = models.ForeignKey('Lophocphan', models.DO_NOTHING, db_column='MaLop')
    ngaydangky = models.DateTimeField(db_column='NgayDangKy')

    class Meta:
        managed = False
        db_table = 'DANGKY'


class Diem(models.Model):
    # Khóa ngoại ghép (MaSV, MaLop) -> DANGKY: Django chưa hỗ trợ, nên khai báo 2 cột thường.
    pk = models.CompositePrimaryKey('masv', 'malop')
    masv = models.CharField(db_column='MaSV', max_length=12)
    malop = models.CharField(db_column='MaLop', max_length=20)
    diemquatrinh = models.DecimalField(db_column='DiemQuaTrinh', max_digits=4, decimal_places=2, blank=True, null=True)
    diemthi = models.DecimalField(db_column='DiemThi', max_digits=4, decimal_places=2, blank=True, null=True)
    diemtongket = models.DecimalField(db_column='DiemTongKet', max_digits=4, decimal_places=2, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'DIEM'


class Giangvien(models.Model):
    magv = models.CharField(db_column='MaGV', primary_key=True, max_length=10)
    hoten = models.CharField(db_column='HoTen', max_length=100)
    email = models.CharField(db_column='Email', unique=True, max_length=100, blank=True, null=True)
    makhoa = models.ForeignKey('Khoa', models.DO_NOTHING, db_column='MaKhoa')

    class Meta:
        managed = False
        db_table = 'GIANGVIEN'


class Hocky(models.Model):
    mahk = models.CharField(db_column='MaHK', primary_key=True, max_length=10)
    namhoc = models.CharField(db_column='NamHoc', max_length=9)
    hockyso = models.IntegerField(db_column='HocKySo')
    ngaybatdaudk = models.DateTimeField(db_column='NgayBatDauDK')
    ngayketthucdk = models.DateTimeField(db_column='NgayKetThucDK')
    tinchitoida = models.IntegerField(db_column='TinChiToiDa')

    class Meta:
        managed = False
        db_table = 'HOCKY'


class Khoa(models.Model):
    makhoa = models.CharField(db_column='MaKhoa', primary_key=True, max_length=10)
    tenkhoa = models.CharField(db_column='TenKhoa', unique=True, max_length=100)

    class Meta:
        managed = False
        db_table = 'KHOA'


class Lichhoc(models.Model):
    malich = models.AutoField(db_column='MaLich', primary_key=True)
    malop = models.ForeignKey('Lophocphan', models.DO_NOTHING, db_column='MaLop')
    maphong = models.ForeignKey('Phonghoc', models.DO_NOTHING, db_column='MaPhong')
    thu = models.IntegerField(db_column='Thu')
    tietbatdau = models.IntegerField(db_column='TietBatDau')
    sotiet = models.IntegerField(db_column='SoTiet')

    class Meta:
        managed = False
        db_table = 'LICHHOC'
        unique_together = (('malop', 'thu', 'tietbatdau'),)


class Lophocphan(models.Model):
    malop = models.CharField(db_column='MaLop', primary_key=True, max_length=20)
    mamon = models.ForeignKey('Monhoc', models.DO_NOTHING, db_column='MaMon')
    mahk = models.ForeignKey(Hocky, models.DO_NOTHING, db_column='MaHK')
    magv = models.ForeignKey(Giangvien, models.DO_NOTHING, db_column='MaGV')
    nhom = models.IntegerField(db_column='Nhom')
    sisotoida = models.SmallIntegerField(db_column='SiSoToiDa')
    sisohientai = models.SmallIntegerField(db_column='SiSoHienTai')

    class Meta:
        managed = False
        db_table = 'LOPHOCPHAN'
        unique_together = (('mamon', 'mahk', 'nhom'),)


class Monhoc(models.Model):
    mamon = models.CharField(db_column='MaMon', primary_key=True, max_length=10)
    tenmon = models.CharField(db_column='TenMon', max_length=100)
    sotinchi = models.IntegerField(db_column='SoTinChi')
    tylequatrinh = models.DecimalField(db_column='TyLeQuaTrinh', max_digits=3, decimal_places=2)
    makhoa = models.ForeignKey(Khoa, models.DO_NOTHING, db_column='MaKhoa')

    class Meta:
        managed = False
        db_table = 'MONHOC'


class Montienquyet(models.Model):
    pk = models.CompositePrimaryKey('mamon', 'mamontq')
    mamon = models.ForeignKey(Monhoc, models.DO_NOTHING, db_column='MaMon')
    mamontq = models.ForeignKey(Monhoc, models.DO_NOTHING, db_column='MaMonTQ', related_name='montienquyet_mamontq_set')

    class Meta:
        managed = False
        db_table = 'MONTIENQUYET'


class Phonghoc(models.Model):
    maphong = models.CharField(db_column='MaPhong', primary_key=True, max_length=10)
    succhua = models.SmallIntegerField(db_column='SucChua')

    class Meta:
        managed = False
        db_table = 'PHONGHOC'


class Sinhvien(models.Model):
    masv = models.CharField(db_column='MaSV', primary_key=True, max_length=12)
    hoten = models.CharField(db_column='HoTen', max_length=100)
    ngaysinh = models.DateField(db_column='NgaySinh', blank=True, null=True)
    gioitinh = models.CharField(db_column='GioiTinh', max_length=3, blank=True, null=True)
    email = models.CharField(db_column='Email', unique=True, max_length=100, blank=True, null=True)
    namnhaphoc = models.SmallIntegerField(db_column='NamNhapHoc', blank=True, null=True)
    makhoa = models.ForeignKey(Khoa, models.DO_NOTHING, db_column='MaKhoa')

    class Meta:
        managed = False
        db_table = 'SINHVIEN'


class Taikhoan(models.Model):
    tendangnhap = models.CharField(db_column='TenDangNhap', primary_key=True, max_length=50)
    matkhauhash = models.CharField(db_column='MatKhauHash', max_length=255)
    vaitro = models.CharField(db_column='VaiTro', max_length=10)
    masv = models.OneToOneField(Sinhvien, models.DO_NOTHING, db_column='MaSV', blank=True, null=True)
    magv = models.OneToOneField(Giangvien, models.DO_NOTHING, db_column='MaGV', blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'TAIKHOAN'
