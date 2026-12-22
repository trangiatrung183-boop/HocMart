# TÁC DỤNG: Định nghĩa cơ sở dữ liệu. Dựng bảng SQLAlchemy từ app/schema.json, thêm cột/bảng mở rộng,
#   unique index, CHECK constraint; tạo engine kết nối SQL Server từ biến môi trường HOCMART_*.
# NHẬN TỪ: app/main.py, app/service.py, app/demo_integrations.py, scripts/*, tests/*.
# GỬI ĐẾN / CHUYỂN TIẾP:
#   -> app/schema.json : đọc cấu trúc 36 bảng gốc
#   -> SQL Server      : qua pyodbc (engine)
"""SQL Server schema from the document, plus explicit local app extensions."""
import json
import os
import re
from pathlib import Path
from sqlalchemy import (MetaData, Table, Column, BigInteger, Integer, SmallInteger,
    String, Unicode, UnicodeText, Boolean, Numeric, DateTime, ForeignKey, Identity,
    Index, CheckConstraint, create_engine, text)
from sqlalchemy.dialects.mssql import DATETIME2
from sqlalchemy.engine import URL

ROOT = Path(__file__).resolve().parents[1]
metadata = MetaData()
schema = json.loads(Path(__file__).with_name('schema.json').read_text(encoding='utf-8'))
def datatype(raw):
    name = raw.split('(')[0]
    args = raw[raw.find('(')+1:-1].split(',') if '(' in raw else []
    if name == 'BIGINT': return BigInteger()
    if name in ('INT','TINYINT'): return Integer()
    if name == 'BIT': return Boolean()
    if name == 'DATETIME2': return DATETIME2(precision=0)
    if name == 'DECIMAL': return Numeric(*map(int,args))
    if name == 'NVARCHAR': return UnicodeText() if args[0]=='MAX' else Unicode(int(args[0]))
    return String(int(args[0]))

tables = {}
for name, fields in schema.items():
    columns = []
    for f in fields:
        options = []
        if f['identity']: options.append(Identity(start=1))
        if f['fk']: options.append(ForeignKey(f['fk'], name=f"FK_{name}_{f['name']}", use_alter=True))
        columns.append(Column(f['name'], datatype(f['type']), *options, primary_key=f['pk'], nullable=f['nullable'], unique=f['unique']))
    tables[name] = Table(name, metadata, *columns)

def extra(name, *cols):
    for col in cols: tables[name].append_column(col)
extra('TaiKhoan', Column('maKhoiPhucHash',String(64)))
extra('SanPham', Column('noiBat',Boolean(),nullable=False,server_default='0'), Column('minhHoa',String(30),nullable=False,server_default="'notebook'"))
extra('DanhMuc',Column('minhHoa',String(30),nullable=False,server_default="'tools'"))
extra('DonHang',Column('maPhienKhach',String(128)),Column('chuSoHuuKhoa',String(128),nullable=False),Column('daNhaTon',Boolean(),nullable=False,server_default='0'),Column('trangThaiTruocNgoaiLe',String(40)),Column('lyDoNgoaiLe',Unicode(2000)),Column('capNhatLuc',DATETIME2(precision=0),nullable=False))
extra('YeuCauHoTro',Column('taiKhoanId',BigInteger,ForeignKey('TaiKhoan.id')),Column('maPhienKhach',String(128)),Column('tenKhach',Unicode(150),nullable=False))
extra('TinNhanHoTro',Column('tenNguoiGui',Unicode(150),nullable=False))
extra('ChiTietYeuCauDoiTra',Column('hangTot',Integer),Column('hangHong',Integer),Column('hangCachLy',Integer))
extra('ChiTietPhieuKho',Column('tonTruoc',Integer))
extra('DeNghiHoanTien',Column('chungTuHoan',Unicode(2048)))
extra('VanDon',
      Column('nguoiGiaoId',BigInteger,ForeignKey('TaiKhoan.id',name='FK_VanDon_NguoiGiao')),
      Column('tienChuyenCOD',Numeric(18,0)),
      Column('maKeCOD',String(64)))
tables['YeuThich']=Table('YeuThich',metadata,Column('taiKhoanId',BigInteger,ForeignKey('TaiKhoan.id'),primary_key=True),Column('sanPhamId',BigInteger,ForeignKey('SanPham.id'),primary_key=True))
tables['TepTaiLen']=Table('TepTaiLen',metadata,Column('id',String(50),primary_key=True),Column('chuPhien',String(128),nullable=False),Column('taiKhoanId',BigInteger,ForeignKey('TaiKhoan.id')),Column('loaiTep',String(100),nullable=False),Column('dungLuong',Integer,nullable=False),Column('taoLuc',DATETIME2(precision=0),nullable=False))
tables['GioiHanTruyCap']=Table('GioiHanTruyCap',metadata,Column('ma',String(150),primary_key=True),Column('soLan',Integer,nullable=False),Column('hetHan',DATETIME2(precision=0),nullable=False))

def unique(name, table, cols, where=None):
    Index(name,*[tables[table].c[c] for c in cols],unique=True,mssql_where=text(where) if where else None)
unique('UX_DiaChi_MacDinh','DiaChi',['taiKhoanId'],'macDinh = 1')
unique('UX_GioHang_TaiKhoan','GioHang',['taiKhoanId'],'taiKhoanId IS NOT NULL')
unique('UX_GioHang_Khach','GioHang',['maPhienKhach'],'maPhienKhach IS NOT NULL')
for name, table, cols in [('UX_ChiTietGio','ChiTietGioHang',['gioId','bienTheId']),('UX_DongDon','ChiTietDonHang',['donId','bienTheId']),('UX_DongTra','ChiTietYeuCauDoiTra',['yeuCauId','dongDonId']),('UX_VanDon_Tracking','VanDon',['donViVanChuyenId','trackingNumber']),('UX_VanDon_Event','LichSuVanChuyen',['vanDonId','maSuKien'])]: unique(name,table,cols)
unique('UX_COD_ThuMotLan','GiaoDichThanhToan',['donId'],"loai = 'COD_COLLECTION' AND trangThai = 'SUCCESS'")
unique('UX_VanDon_MaKeCOD','VanDon',['maKeCOD'],'maKeCOD IS NOT NULL')
unique('UX_Hoan_ChungTu','GiaoDichThanhToan',['maChungTuThuCong'],'maChungTuThuCong IS NOT NULL')
unique('UX_Hoan_DeNghi','GiaoDichThanhToan',['deNghiHoanId'],'deNghiHoanId IS NOT NULL')
unique('UX_Xuat_MotLan','PhieuKho',['donId'],"loai = 'XUAT'")
unique('UX_Huy_ChoDuyet','YeuCauHuy',['donId'],"trangThai = 'REQUESTED'")
for name, expression in {
    'TonKho':'tonThucTe >= 0 AND tonDaGiu >= 0 AND tonHong >= 0 AND tonCachLy >= 0 AND tonDaGiu <= tonThucTe',
    'GioHang':'(taiKhoanId IS NULL AND maPhienKhach IS NOT NULL) OR (taiKhoanId IS NOT NULL AND maPhienKhach IS NULL)',
    'ChiTietGioHang':'soLuong > 0', 'BienThe':'gia >= 0',
    'DonHang':'tienHang >= 0 AND tienGiam >= 0 AND tienGiam <= tienHang AND phiGiao >= 0 AND tongThanhToan = tienHang - tienGiam + phiGiao',
    'ChiTietDonHang':'soLuong > 0 AND donGiaSnapshot >= 0 AND giamGiaPhanBo >= 0 AND giamGiaPhanBo <= soLuong * donGiaSnapshot',
    'KhuyenMai':"ketThuc > batDau AND giaTriGiam >= 0 AND (loaiGiam <> 'PERCENT' OR giaTriGiam <= 100)",
    'DanhGia':'soSao BETWEEN 1 AND 5', 'ChiTietYeuCauDoiTra':'soLuong > 0',
    'GiaoDichThanhToan':"soTien > 0 AND ((loai = 'REFUND' AND giaoDichGocId IS NOT NULL AND deNghiHoanId IS NOT NULL) OR (loai <> 'REFUND' AND giaoDichGocId IS NULL AND deNghiHoanId IS NULL))",
    'DeNghiHoanTien':'soTien > 0', 'PhienDangNhap':'hetHanLuc > taoLuc',
    'MaXacThuc':'hetHanLuc > taoLuc AND soLanSai >= 0', 'TaiKhoan':'soLanSai >= 0'
}.items(): tables[name].append_constraint(CheckConstraint(expression,name='CK_'+name))
for table, col in [('DonHang','taiKhoanId'),('LichSuDonHang','donId'),('ChiTietDonHang','donId'),('SanPham','danhMucId'),('BienThe','sanPhamId'),('YeuCauDoiTra','donId'),('TinNhanHoTro','yeuCauId')]:Index('IX_'+table+'_'+col,tables[table].c[col])

DB_NAME=os.getenv('HOCMART_DATABASE','HocMartFastAPI')
if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,60}',DB_NAME): raise ValueError('Tên database không hợp lệ')
def make_engine(database=DB_NAME):
    connection=os.getenv('HOCMART_ODBC')
    if not connection:
        connection=f"DRIVER={{{os.getenv('HOCMART_DRIVER','ODBC Driver 18 for SQL Server')}}};SERVER={os.getenv('HOCMART_SERVER','localhost')};DATABASE={database};Trusted_Connection=yes;Encrypt=yes;TrustServerCertificate=yes;"
    return create_engine(URL.create('mssql+pyodbc',query={'odbc_connect':connection}),pool_pre_ping=True,connect_args={'timeout':5})
engine=make_engine()
