# TÁC DỤNG: Khởi tạo database: tạo DB nếu chưa có, tạo bảng (create_all), nâng cấp cột thiếu,
#   nạp vai trò, cấu hình và dữ liệu mẫu. Không xóa dữ liệu có sẵn.
# NHẬN TỪ: start-demo.ps1, tests/test_api.py, tests/test_demo_gateways.py, chạy tay.
# GỬI ĐẾN / CHUYỂN TIẾP:
#   -> app/database.py : engine, make_engine, metadata, tables
#   -> app/service.py  : ROLES, now, Service
#   -> app/seed.json   : dữ liệu mẫu
#   -> SQL Server
"""Create a new dedicated SQL Server database; never drops existing objects."""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sqlalchemy import text,select
from sqlalchemy.schema import CreateTable,CreateIndex,AddConstraint
from sqlalchemy.dialects import mssql
from app.database import engine,make_engine,metadata,tables as T,ROOT,DB_NAME
from app.service import now,ROLES,Service

def main():
    with make_engine('master').connect().execution_options(isolation_level='AUTOCOMMIT') as c:
        if not c.execute(text('SELECT name FROM sys.databases WHERE name=:n'),{'n':DB_NAME}).scalar():c.execute(text(f'CREATE DATABASE [{DB_NAME}]'))
    metadata.create_all(engine)
    with engine.begin() as c:
        if not c.execute(text("SELECT COL_LENGTH('DeNghiHoanTien','chungTuHoan')")).scalar():
            c.execute(text('ALTER TABLE DeNghiHoanTien ADD chungTuHoan NVARCHAR(2048) NULL'))
        if c.execute(text("SELECT COL_LENGTH('VanDon','nguoiGiaoId')")).scalar() is None:
            c.execute(text('ALTER TABLE VanDon ADD nguoiGiaoId BIGINT NULL CONSTRAINT FK_VanDon_NguoiGiao REFERENCES TaiKhoan(id), tienChuyenCOD NUMERIC(18,0) NULL, maKeCOD VARCHAR(64) NULL'))
            c.execute(text('CREATE UNIQUE INDEX UX_VanDon_MaKeCOD ON VanDon(maKeCOD) WHERE maKeCOD IS NOT NULL'))
    with engine.begin() as c:
        for role,name in ROLES.items():
            if not c.execute(select(T['VaiTro']).where(T['VaiTro'].c.ma==role)).first():c.execute(T['VaiTro'].insert().values(ma=role,ten=name))
        settings = T['ThamSoCauHinh']
        for key, old, new in [
            ('name', 'HọcMart', 'LearnSmart'),
            ('email', 'hello@hocmart.vn', 'learnsmart@example.com'),
        ]:
            value = c.execute(select(settings.c.giaTri).where(settings.c.ma == key)).scalar()
            if value is not None and json.loads(value) == old:
                c.execute(settings.update().where(
                    settings.c.ma == key, settings.c.giaTri == value
                ).values(giaTri=json.dumps(new, ensure_ascii=False), capNhatLuc=now()))
        if not c.execute(select(T['SanPham'].c.id)).first():
            seed=json.loads((ROOT/'app/seed.json').read_text(encoding='utf-8'));cm={};pm={}
            for cat in seed['categories']:cm[cat['id']]=c.execute(T['DanhMuc'].insert().values(ten=cat['name'],moTa='',thuTu=cat['sort'],trangThai='ACTIVE',minhHoa=cat['art'])).inserted_primary_key[0]
            for p in seed['products']:pm[p['id']]=c.execute(T['SanPham'].insert().values(danhMucId=cm[p['categoryId']],ten=p['name'],moTa=p['description'],trangThai='ACTIVE',noiBat=p['featured'],minhHoa=p['art'])).inserted_primary_key[0]
            for v in seed['variants']:
                vid=c.execute(T['BienThe'].insert().values(sanPhamId=pm[v['productId']],sku=v['sku'],thuocTinh=v['name'],gia=v['price'],trangThai='ACTIVE')).inserted_primary_key[0]
                c.execute(T['TonKho'].insert().values(bienTheId=vid,tonThucTe=v['physical'],tonDaGiu=0,tonHong=0,tonCachLy=0))
            c.execute(T['KhuyenMai'].insert().values(maCode='CHAOBAN',loaiGiam='PERCENT',giaTriGiam=10,mucGiamToiDa=30000,giaTriDonToiThieu=100000,batDau=now().replace(month=1,day=1),ketThuc=now().replace(year=now().year+5),gioiHanTong=100,gioiHanMoiTaiKhoan=1,trangThai='ACTIVE'))
    dialect=mssql.dialect();sql=['-- LearnSmart: 36 bảng từ ERD + 3 bảng mở rộng ứng dụng.\n-- Tạo mới trong database rỗng; init_db.py dùng create_all an toàn khi chạy lại.']
    for table in metadata.sorted_tables:sql.append(str(CreateTable(table).compile(dialect=dialect))+';\nGO')
    for table in metadata.tables.values():
        for fk in table.foreign_key_constraints:
            if fk.use_alter:sql.append(str(AddConstraint(fk).compile(dialect=dialect))+';\nGO')
        for idx in table.indexes:sql.append(str(CreateIndex(idx).compile(dialect=dialect))+';\nGO')
    (ROOT/'sql/schema.sql').write_text('\n\n'.join(sql),encoding='utf-8')
    print(f'Đã khởi tạo {DB_NAME}: {len(metadata.tables)} bảng, SQL Server. Không xóa dữ liệu có sẵn.')
if __name__=='__main__':main()
