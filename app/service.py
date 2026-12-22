# TÁC DỤNG: Toàn bộ nghiệp vụ. Service.execute(action, data) chuyển mỗi action đến handler:
#   tài khoản/giỏ/quote/checkout (ngay trong execute), order_action, return_action, cod,
#   admin_action, stock_action, review_action, ticket_action. Service.view() dựng dữ liệu
#   trả về giao diện, lọc theo vai trò. Quản lý tồn kho, trạng thái đơn, tiền, lịch sử, thông báo.
# NHẬN TỪ: app/main.py (mỗi request), app/demo_integrations.py (gọi lại execute/order_action),
#   scripts/init_db.py (ROLES, now).
# GỬI ĐẾN / CHUYỂN TIẾP:
#   -> app/database.py         : tables (đọc/ghi mọi bảng qua SQLAlchemy)
#   -> app/demo_integrations.py: action requestOtp/verifyOtp/startOnline/finishDemoPayment/
#                                createDemoShipment/demoShippingEvent khi chế độ demo bật
#   -> app/security.py         : băm mật khẩu, digest, token
#   -> app/main.py             : trả {result} và view() để main.py đóng gói JSON
"""Business transactions. All writes run within SQL Server transactions."""
import json
import secrets
import re
from datetime import datetime,timedelta,timezone
from decimal import Decimal
from sqlalchemy import select,update,delete,func,and_,or_,text
from .database import tables as T
from . import demo_integrations as demo
from .security import digest,token,hash_password,verify_password

ROLES={'CUSTOMER':'Khách hàng','ADMIN':'Quản trị viên','SALES':'Bán hàng','WAREHOUSE':'Nhân viên kho','COURIER':'Người giao hàng','ACCOUNTANT':'Kế toán'}
STATES={'WAIT_PAYMENT':'Chờ thanh toán','INSPECTION_MISMATCH':'Kiểm nhận thiếu · Chờ bán hàng xử lý','PENDING':'Chờ xác nhận','CONFIRMED':'Đã xác nhận','PACKING':'Đang đóng gói','PACKED':'Đã đóng gói','HOLD':'Chờ xử lý ngoại lệ','HANDED':'Đã bàn giao','SHIPPING':'Đang giao','DELIVERED':'Đã giao','EXCEPTION':'Giao chưa thành công','RETURNING':'Đang hoàn về','RETURNED':'Đã nhận hoàn','CANCELLED':'Đã hủy'}
def now(): return datetime.now(timezone.utc).replace(tzinfo=None,microsecond=0)
def iso(v):return v.isoformat()+'Z' if isinstance(v,datetime) else v
def code(p):return p+secrets.token_hex(6).upper()
class Fault(Exception):
    def __init__(self,message,status=400):self.message=message;self.status=status
def check(condition,message,status=400):
    if not condition:raise Fault(message,status)
def string(v,n=500):return str(v if v is not None else '').strip()[:n]
def required(v,label,n=500):
    s=string(v,n);check(s,'Vui lòng nhập '+label+'.');return s
def number(v,minimum=0,maximum=10**12):
    try:
        n=Decimal(str(v));check(n.is_finite() and n==int(n) and minimum<=n<=maximum,'Giá trị số không hợp lệ.');return int(n)
    except (ValueError,TypeError,ArithmeticError):raise Fault('Giá trị số không hợp lệ.')
def phone(v):
    p=string(v,20);check(re.fullmatch(r'0\d{9}',p),'Số điện thoại phải gồm 10 chữ số, bắt đầu bằng 0.');return p

class Service:
    def __init__(self,c,ctx):self.c=c;self.ctx=ctx;self.u=None
    def rows(self,name,where=None):
        q=select(T[name]);q=q.where(where) if where is not None else q
        return [dict(r) for r in self.c.execute(q).mappings()]
    def one(self,name,pk,required_row=True):
        table=T[name];key=list(table.primary_key)[0]
        r=self.c.execute(select(table).where(key==pk)).mappings().first()
        check(r or not required_row,'Không tìm thấy dữ liệu.',404)
        return dict(r) if r else None
    def insert(self,name,**values):
        result=self.c.execute(T[name].insert().values(**values));return result.inserted_primary_key[0]
    def edit(self,name,pk,**values):self.c.execute(update(T[name]).where(list(T[name].primary_key)[0]==pk).values(**values))
    def remove(self,name,where):self.c.execute(delete(T[name]).where(where))
    def role(self,*rs):check(self.u and any(r in self.u['roles'] for r in rs),'Bạn không có quyền thực hiện thao tác này.',403)
    def user(self):check(self.u,'Vui lòng đăng nhập.',401);return self.u
    def authenticate(self):
        sessions=self.rows('PhienDangNhap',and_(T['PhienDangNhap'].c.tokenHash==self.ctx['hash'],T['PhienDangNhap'].c.thuHoiLuc.is_(None),T['PhienDangNhap'].c.hetHanLuc>now()))
        if sessions:
            u=self.one('TaiKhoan',sessions[0]['taiKhoanId']);
            if u['trangThai']=='ACTIVE':self.u={**u,'roles':[r['vaiTroMa'] for r in self.rows('TaiKhoanVaiTro',T['TaiKhoanVaiTro'].c.taiKhoanId==u['id'])]}
    def rate(self,prefix,limit=20):
        key=prefix+':'+self.ctx['ip'];r=self.one('GioiHanTruyCap',key,False)
        if not r:self.insert('GioiHanTruyCap',ma=key,soLan=1,hetHan=now()+timedelta(minutes=15))
        elif r['hetHan']<now():self.edit('GioiHanTruyCap',key,soLan=1,hetHan=now()+timedelta(minutes=15))
        else:
            check(r['soLan']<limit,'Thao tác quá nhiều lần. Vui lòng thử lại sau.',429);self.edit('GioiHanTruyCap',key,soLan=r['soLan']+1)
    def notify(self,uid,message):
        if uid:self.insert('ThongBao',taiKhoanNhanId=uid,kenh='IN_APP',noiDung=message,trangThai='UNREAD',taoLuc=now())
    def audit(self,action,entity=''):
        self.insert('NhatKyHeThong',nguoiThaoTacId=self.u['id'] if self.u else None,hanhDong=action,loaiDoiTuong='HOCMART',maDoiTuong=string(entity,128),noiDung=action,taoLuc=now())
    def history(self,o,status,note):
        self.insert('LichSuDonHang',donId=o['id'],nguoiThaoTacId=self.u['id'] if self.u else None,trangThaiCu=o['trangThaiDon'],trangThaiMoi=status,noiDung=note,taoLuc=now())
        self.edit('DonHang',o['id'],trangThaiDon=status,capNhatLuc=now());o['trangThaiDon']=status
    def cfg(self):
        cfg=dict(name='LearnSmart',phone='028 7300 8899',email='learnsmart@example.com',address='TP. Hồ Chí Minh',shippingFee=25000,freeShippingAt=300000,returnDays=7,lowStock=10)
        cfg.update({r['ma']:json.loads(r['giaTri']) for r in self.rows('ThamSoCauHinh')})
        return cfg
    def cart(self):
        q=T['GioHang'].c.taiKhoanId==self.u['id'] if self.u else T['GioHang'].c.maPhienKhach==self.ctx['hash']
        rows=self.rows('GioHang',q)
        if rows:return rows[0]['id']
        return self.insert('GioHang',taiKhoanId=self.u['id'] if self.u else None,maPhienKhach=None if self.u else self.ctx['hash'])
    def variant(self,vid):
        v=self.one('BienThe',number(vid,1));p=self.one('SanPham',v['sanPhamId']);cat=self.one('DanhMuc',p['danhMucId']);stock=self.one('TonKho',v['id']);return v,p,cat,stock
    def sellable(self,vid,qty):
        v,p,cat,stock=self.variant(vid);check(v['trangThai']==p['trangThai']==cat['trangThai']=='ACTIVE','Sản phẩm đã ngừng bán.');check(stock['tonThucTe']-stock['tonDaGiu']>=qty,f"{p['ten']}: chỉ còn {stock['tonThucTe']-stock['tonDaGiu']} sản phẩm.");return v,p,stock
    def own(self,o,d):
        check((self.u and o['taiKhoanId']==self.u['id']) or (not o['taiKhoanId'] and o['maPhienKhach']==self.ctx['hash']) or (d.get('code')==o['maDon'] and d.get('phone')==o['soDienThoaiNhan']),'Không có quyền truy cập đơn hàng.',403)
    def files(self,urls):
        check(isinstance(urls,list) and len(urls)<=5,'Tối đa 5 ảnh.')
        for url in urls:
            check(isinstance(url,str) and re.fullmatch(r'/api/files/[a-f0-9]{32}\.(png|jpg|webp)',url),'Tệp không hợp lệ.')
            f=self.one('TepTaiLen',url.rsplit('/',1)[1],False)
            check(f and (f['chuPhien']==self.ctx['hash'] or self.u and f['taiKhoanId']==self.u['id']),'Bạn không sở hữu tệp này.',403)
        return urls
    def address(self,d):return dict(tenNguoiNhan=required(d.get('name'),'họ tên',150),soDienThoai=phone(d.get('phone')),diaChiDayDu=required(d.get('address'),'địa chỉ',1000))
    def expire_online_orders(self):
        for order in self.rows('DonHang', and_(T['DonHang'].c.trangThaiDon=='WAIT_PAYMENT',T['DonHang'].c.hanThanhToan<=now())):
            self.cancel(order,'Hết hạn thanh toán')

    def payment(self,oid):
        rows=self.rows('GiaoDichThanhToan',and_(T['GiaoDichThanhToan'].c.donId==oid,T['GiaoDichThanhToan'].c.trangThai=='SUCCESS'))
        paid=sum(r['soTien'] for r in rows if r['loai'] in ('COD_COLLECTION','ONLINE'));refunded=sum(r['soTien'] for r in rows if r['loai']=='REFUND');return int(paid),int(refunded)
    def refresh_payment(self,oid):
        paid,refunded=self.payment(oid);status='REFUNDED' if paid and refunded==paid else 'PARTIAL_REFUND' if refunded else 'PAID' if paid else 'UNPAID';self.edit('DonHang',oid,trangThaiThanhToan=status)
    def quote(self,d):
        method=d.get('method','COD')
        check(method=='COD' or method=='ONLINE' and demo.enabled(),'Phương thức thanh toán không khả dụng.')
        selected=d.get('selected',[]);check(isinstance(selected,list) and selected and len(set(selected))==len(selected),'Chọn sản phẩm cần đặt.')
        cart=self.cart();items=self.rows('ChiTietGioHang',T['ChiTietGioHang'].c.gioId==cart);lines=[]
        for vid in selected:
            item=next((i for i in items if i['bienTheId']==number(vid,1)),None);check(item,'Giỏ hàng đã thay đổi.')
            v,p,_=self.sellable(vid,item['soLuong']);lines.append(dict(variantId=v['id'],productId=p['id'],name=p['ten'],art=p['minhHoa'],variant=v['thuocTinh'],sku=v['sku'],price=int(v['gia']),qty=item['soLuong'],discount=0))
        subtotal=sum(l['price']*l['qty'] for l in lines);discount=0;coupon=None
        if string(d.get('coupon')):
            found=self.rows('KhuyenMai',T['KhuyenMai'].c.maCode==string(d['coupon']).upper());coupon=found[0] if found else None
            check(coupon and coupon['trangThai']=='ACTIVE' and coupon['batDau']<=now()<coupon['ketThuc'],'Mã giảm giá không tồn tại hoặc đã hết hạn.')
            orders=self.rows('DonHang',and_(T['DonHang'].c.khuyenMaiId==coupon['id'],T['DonHang'].c.luotKhuyenMaiConTinh==True))
            check(not coupon['gioiHanTong'] or len(orders)<coupon['gioiHanTong'],'Mã đã hết lượt.');check(subtotal>=coupon['giaTriDonToiThieu'],'Chưa đủ giá trị đơn tối thiểu của mã.')
            if coupon['gioiHanMoiTaiKhoan']:
                self.user();check(sum(o['taiKhoanId']==self.u['id'] for o in orders)<coupon['gioiHanMoiTaiKhoan'],'Bạn đã dùng hết lượt mã này.')
            discount=min(subtotal,int(subtotal*coupon['giaTriGiam']/100) if coupon['loaiGiam']=='PERCENT' else int(coupon['giaTriGiam']),int(coupon['mucGiamToiDa'] or subtotal))
        allocated=0
        for i,l in enumerate(lines):l['discount']=discount-allocated if i==len(lines)-1 else discount*l['price']*l['qty']//subtotal;allocated+=l['discount']
        cfg=self.cfg();shipping=0 if subtotal>=cfg['freeShippingAt'] else cfg['shippingFee'];total=subtotal-discount+shipping
        payload=dict(method=method,lines=lines,subtotal=subtotal,discount=discount,shipping=shipping,total=total,couponId=coupon['id'] if coupon else None)
        payload['signature']=digest(json.dumps(payload,sort_keys=True,ensure_ascii=False));return payload
    def revoke(self,uid):self.c.execute(update(T['PhienDangNhap']).where(T['PhienDangNhap'].c.taiKhoanId==uid).values(thuHoiLuc=now()))
    def session(self,uid):
        self.c.execute(update(T['PhienDangNhap']).where(T['PhienDangNhap'].c.tokenHash==self.ctx['hash']).values(thuHoiLuc=now()))
        # Reuse an existing token row, preserving uniqueness.
        old=self.rows('PhienDangNhap',T['PhienDangNhap'].c.tokenHash==self.ctx['hash'])
        vals=dict(taiKhoanId=uid,vaiTroTaiLucCap=','.join(r['vaiTroMa'] for r in self.rows('TaiKhoanVaiTro',T['TaiKhoanVaiTro'].c.taiKhoanId==uid)),taoLuc=now(),hetHanLuc=now()+timedelta(days=7),thuHoiLuc=None)
        if old:self.edit('PhienDangNhap',old[0]['id'],**vals)
        else:self.insert('PhienDangNhap',tokenHash=self.ctx['hash'],**vals)
        self.authenticate()
    def merge(self,uid):
        guest=self.rows('GioHang',T['GioHang'].c.maPhienKhach==self.ctx['hash']);target=self.cart();skipped=0
        if not guest:return ''
        for item in self.rows('ChiTietGioHang',T['ChiTietGioHang'].c.gioId==guest[0]['id']):
            old=self.rows('ChiTietGioHang',and_(T['ChiTietGioHang'].c.gioId==target,T['ChiTietGioHang'].c.bienTheId==item['bienTheId']));qty=item['soLuong']+(old[0]['soLuong'] if old else 0)
            try:self.sellable(item['bienTheId'],qty)
            except Fault:skipped+=1;continue
            if old:self.edit('ChiTietGioHang',old[0]['id'],soLuong=qty)
            else:self.insert('ChiTietGioHang',gioId=target,bienTheId=item['bienTheId'],soLuong=qty)
        self.remove('ChiTietGioHang',T['ChiTietGioHang'].c.gioId==guest[0]['id']);self.remove('GioHang',T['GioHang'].c.id==guest[0]['id']);return f'{skipped} mặt hàng không được gộp do thiếu tồn hoặc ngừng bán.' if skipped else ''
    def cancel(self,o,note):
        if not o['daNhaTon']:
            for l in self.rows('ChiTietDonHang',T['ChiTietDonHang'].c.donId==o['id']):
                v=self.one('TonKho',l['bienTheId']);self.edit('TonKho',l['bienTheId'],tonDaGiu=v['tonDaGiu']-l['soLuong'])
        self.edit('DonHang',o['id'],daNhaTon=True,luotKhuyenMaiConTinh=False);self.history(o,'CANCELLED',note)
        self.c.execute(update(T['YeuCauHuy']).where(and_(T['YeuCauHuy'].c.donId==o['id'],T['YeuCauHuy'].c.trangThai.in_(['REQUESTED','WAIT_WAREHOUSE']))).values(trangThai='APPROVED',khoXacNhanDungLuc=now() if self.u and 'WAREHOUSE' in self.u['roles'] else None))
        self.notify(o['taiKhoanId'],f"Đơn {o['maDon']} đã hủy.")
    def movement(self,kind,lines,reference,reason='',oid=None,rid=None,status='POSTED'):
        mid=self.insert('PhieuKho',maPhieu=code('PK'),loai=kind,trangThai=status,donId=oid,yeuCauDoiTraId=rid,nguoiLapId=self.u['id'],lyDo=reason,chungTu=reference,taoLuc=now(),hoanTatLuc=now() if status=='POSTED' else None)
        for l in lines:
            self.insert('ChiTietPhieuKho',phieuId=mid,bienTheId=l['variantId'],dongDonId=l.get('lineId'),soLuongDuKien=l.get('qty'),soLuongThucNhan=l.get('received',l.get('qty')),soDemKiemKe=l.get('count'),phanLoai='MIXED' if 'good' in l else 'GOOD',bienDongTonThucTe=l.get('delta',l.get('good',0)),bienDongTonGiu=l.get('reserved',0),bienDongTonHong=l.get('damaged',0),bienDongTonCachLy=l.get('quarantine',0),tonTruoc=l.get('before'))
        return mid

    def execute(self,action,d,otp_verified=False):
        self.authenticate();d=dict(d);d.pop('_demo',None);result={};uid=self.u['id'] if self.u else None
        if action in ('requestOtp','verifyOtp','startOnline','finishDemoPayment','createDemoShipment','demoShippingEvent'):
            check(demo.enabled() and self.ctx['local'],'Mô phỏng chỉ khả dụng trên máy demo.',403)
            if action in ('requestOtp','verifyOtp'):return demo.otp(self,action,d)
            if action in ('startOnline','finishDemoPayment'):return demo.payment(self,action,d)
            return demo.shipping(self,action,d)
        if demo.enabled() and not otp_verified:
            needs_otp=action in ('register','resetPassword') or (action=='profile' and self.u and d.get('phone')!=self.u['soDienThoai'])
            check(not needs_otp,'Vui lòng xác minh OTP.')
        if action in ('register','bootstrap'):
            self.rate('register',10);is_admin=action=='bootstrap'
            if is_admin:
                check(self.ctx['local'],'Khởi tạo quản trị chỉ được thực hiện từ localhost.',403);check(not self.rows('TaiKhoanVaiTro',T['TaiKhoanVaiTro'].c.vaiTroMa=='ADMIN'),'Đã có quản trị.',409)
            p=phone(d.get('phone'));check(not self.rows('TaiKhoan',T['TaiKhoan'].c.soDienThoai==p),'Số điện thoại đã đăng ký.')
            password=required(d.get('password'),'mật khẩu',128);check(len(password)>=10,'Mật khẩu tối thiểu 10 ký tự.');recovery='HM-'+token()
            aid=self.insert('TaiKhoan',hoTen=required(d.get('name'),'họ tên',150),soDienThoai=p,email=string(d.get('email'),254),matKhauHash=hash_password(password),maKhoiPhucHash=digest(recovery),trangThai='ACTIVE',soLanSai=0,taoLuc=now())
            self.insert('TaiKhoanVaiTro',taiKhoanId=aid,vaiTroMa='ADMIN' if is_admin else 'CUSTOMER');self.session(aid);result={'recovery':recovery,'mergeNotice':self.merge(aid)}
            if is_admin:
                for k,v in self.cfg().items():
                    if not self.one('ThamSoCauHinh',k,False):self.insert('ThamSoCauHinh',ma=k,giaTri=json.dumps(v,ensure_ascii=False),kieuDuLieu='INTEGER' if isinstance(v,int) else 'STRING',capNhatBoiId=aid,capNhatLuc=now())
        elif action=='login':
            self.rate('login',30);rows=self.rows('TaiKhoan',T['TaiKhoan'].c.soDienThoai==string(d.get('phone')));a=rows[0] if rows else None
            check(not a or not a['khoaDen'] or a['khoaDen']<now(),'Tài khoản tạm khóa 15 phút.')
            if not a or not verify_password(string(d.get('password'),128),a['matKhauHash']):
                if a:self.edit('TaiKhoan',a['id'],soLanSai=a['soLanSai']+1,khoaDen=now()+timedelta(minutes=15) if a['soLanSai']+1>=5 else None)
                return {'error':'Số điện thoại hoặc mật khẩu không đúng.','status':401}
            check(a['trangThai']=='ACTIVE','Tài khoản đã bị khóa.',403);self.edit('TaiKhoan',a['id'],soLanSai=0,khoaDen=None);self.session(a['id']);result={'mergeNotice':self.merge(a['id'])}
        elif action=='logout':
            self.c.execute(update(T['PhienDangNhap']).where(T['PhienDangNhap'].c.tokenHash==self.ctx['hash']).values(thuHoiLuc=now()));self.u=None
        elif action=='resetPassword':
            self.rate('reset',10);rows=self.rows('TaiKhoan',T['TaiKhoan'].c.soDienThoai==string(d.get('phone')));a=rows[0] if rows else None
            if not a or not otp_verified and not secrets.compare_digest(digest(string(d.get('recovery'),200)),a['maKhoiPhucHash'] or ''):return {'error':'Số điện thoại hoặc mã khôi phục không đúng.','status':400}
            pw=required(d.get('password'),'mật khẩu',128);check(len(pw)>=10,'Mật khẩu tối thiểu 10 ký tự.');recovery='HM-'+token();self.edit('TaiKhoan',a['id'],matKhauHash=hash_password(pw),maKhoiPhucHash=digest(recovery),soLanSai=0,khoaDen=None);self.revoke(a['id']);self.u=None;result={'recovery':recovery}
        elif action=='profile':
            a=self.user();vals=dict(hoTen=required(d.get('name'),'họ tên',150),email=string(d.get('email'),254))
            if d.get('newPassword') or d.get('phone')!=a['soDienThoai']:
                check(verify_password(string(d.get('currentPassword'),128),a['matKhauHash']),'Mật khẩu hiện tại không đúng.');vals['soDienThoai']=phone(d.get('phone'))
            if d.get('newPassword'):
                check(len(d['newPassword'])>=10,'Mật khẩu tối thiểu 10 ký tự.');vals['matKhauHash']=hash_password(d['newPassword']);self.revoke(a['id']);self.session(a['id'])
            self.edit('TaiKhoan',a['id'],**vals)
        elif action=='address':
            self.user();addresses=self.rows('DiaChi',T['DiaChi'].c.taiKhoanId==uid);aid=d.get('id')
            if aid:check(any(a['id']==number(aid,1) for a in addresses),'Địa chỉ không thuộc tài khoản.',403)
            if d.get('remove'):self.remove('DiaChi',T['DiaChi'].c.id==number(aid,1))
            else:
                default=bool(d.get('default')) or not addresses
                if default:self.c.execute(update(T['DiaChi']).where(T['DiaChi'].c.taiKhoanId==uid).values(macDinh=False))
                vals={**self.address(d),'macDinh':default}
                if aid:self.edit('DiaChi',number(aid,1),**vals)
                else:check(len(addresses)<20,'Tối đa 20 địa chỉ.');self.insert('DiaChi',taiKhoanId=uid,**vals)
            addresses=self.rows('DiaChi',T['DiaChi'].c.taiKhoanId==uid)
            if addresses and not any(a['macDinh'] for a in addresses):self.edit('DiaChi',addresses[0]['id'],macDinh=True)
        elif action=='wishlist':
            self.user();pid=number(d.get('id'),1);self.one('SanPham',pid);where=and_(T['YeuThich'].c.taiKhoanId==uid,T['YeuThich'].c.sanPhamId==pid)
            if self.rows('YeuThich',where):self.remove('YeuThich',where)
            else:self.insert('YeuThich',taiKhoanId=uid,sanPhamId=pid)
        elif action=='readNotifications':self.user();self.c.execute(update(T['ThongBao']).where(T['ThongBao'].c.taiKhoanNhanId==uid).values(trangThai='READ'))
        elif action=='cart':
            vid=number(d.get('variantId'),1);cid=self.cart();old=self.rows('ChiTietGioHang',and_(T['ChiTietGioHang'].c.gioId==cid,T['ChiTietGioHang'].c.bienTheId==vid));qty=number(d.get('qty'),0,999)+(old[0]['soLuong'] if old and d.get('add') else 0);check(qty<=999,'Tối đa 999 sản phẩm.')
            if qty:self.sellable(vid,qty)
            if old:
                if qty:self.edit('ChiTietGioHang',old[0]['id'],soLuong=qty)
                else:self.remove('ChiTietGioHang',T['ChiTietGioHang'].c.id==old[0]['id'])
            elif qty:self.insert('ChiTietGioHang',gioId=cid,bienTheId=vid,soLuong=qty)
        elif action=='quote':return self.quote(d)
        elif action=='checkout':
            key=digest((str(uid) if uid else self.ctx['hash'])+':'+required(d.get('key'),'mã yêu cầu',128));existing=self.rows('DonHang',T['DonHang'].c.khoaChongLap==key)
            if existing:return {'orderId':existing[0]['id']}
            q=self.quote(d);check(q['signature']==d.get('signature'),'Giá hoặc phí đã thay đổi. Vui lòng tính lại và xác nhận.',409);a=self.address(d);cfg=self.cfg()
            method=q['method'];status='WAIT_PAYMENT' if method=='ONLINE' else 'PENDING'
            if method=='ONLINE':check(q['total']>0,'Đơn 0 đ vui lòng chọn COD.')
            oid=self.insert('DonHang',maDon=code('HM'),taiKhoanId=uid,khuyenMaiId=q['couponId'],khoaChongLap=key,taoLuc=now(),tenNguoiNhan=a['tenNguoiNhan'],soDienThoaiNhan=a['soDienThoai'],diaChiNhan=a['diaChiDayDu'],ghiChu=string(d.get('note'),2000),phuongThucThanhToan=method,trangThaiDon=status,hanThanhToan=now()+timedelta(minutes=30) if method=='ONLINE' else None,trangThaiThanhToan='UNPAID',tienHang=q['subtotal'],tienGiam=q['discount'],phiGiao=q['shipping'],tongThanhToan=q['total'],maCodeSnapshot=string(d.get('coupon')),luotKhuyenMaiConTinh=bool(q['couponId']),soNgayDoiTraSnapshot=cfg['returnDays'],maPhienKhach=None if uid else self.ctx['hash'],chuSoHuuKhoa=str(uid) if uid else self.ctx['hash'],daNhaTon=False,capNhatLuc=now())
            for l in q['lines']:
                self.insert('ChiTietDonHang',donId=oid,bienTheId=l['variantId'],skuSnapshot=l['sku'],tenSanPhamSnapshot=l['name'],thuocTinhSnapshot=l['variant'],soLuong=l['qty'],donGiaSnapshot=l['price'],giamGiaPhanBo=l['discount'])
                st=self.one('TonKho',l['variantId']);self.edit('TonKho',l['variantId'],tonDaGiu=st['tonDaGiu']+l['qty'])
                self.remove('ChiTietGioHang',and_(T['ChiTietGioHang'].c.gioId==self.cart(),T['ChiTietGioHang'].c.bienTheId==l['variantId']))
            self.history(self.one('DonHang',oid),status,'Đã tạo đơn '+method);self.notify(uid,'Đã tiếp nhận đơn hàng của bạn.');result={'orderId':oid}
        elif action=='lookup':
            self.rate('lookup');orders=self.rows('DonHang',and_(T['DonHang'].c.maDon==string(d.get('code')).upper(),T['DonHang'].c.soDienThoaiNhan==string(d.get('phone'))));check(orders,'Không tìm thấy đơn hàng khớp thông tin.',404);result={'order':self.order_view(orders[0]),'returns':[r for r in self.return_views() if r['orderId']==orders[0]['id']]}
        elif action in ('cancelOrder','approveCancel','stopPacking','orderIssue','resolveIssue','orderStep','assignCourier','remitCOD'):result=self.order_action(action,d)
        elif action in ('returnRequest','returnDecision','inspectReturn','proposeRefund','refund','rejectRefund'):result=self.return_action(action,d)
        elif action in ('codPreview','codConfirm'):result=self.cod(action,d)
        elif action in ('saveCategory','saveProduct','saveVariant','saveCoupon','saveAccount','config'):result=self.admin_action(action,d)
        elif action in ('stockReceive','stockAdjust','approveStock'):result=self.stock_action(action,d)
        elif action in ('review','moderateReview'):result=self.review_action(action,d)
        elif action in ('ticket','ticketLookup','ticketMessage','ticketStatus'):result=self.ticket_action(action,d)
        elif action!='refresh':raise Fault('Thao tác không tồn tại.',404)
        if action not in ('quote','lookup','codPreview','ticketLookup','refresh'):self.audit(action,d.get('id',''))
        return result

    def active_couriers(self):
        accounts,roles=T['TaiKhoan'],T['TaiKhoanVaiTro']
        query=select(accounts.c.id,accounts.c.hoTen.label('name')).join(roles,roles.c.taiKhoanId==accounts.c.id).where(roles.c.vaiTroMa=='COURIER',accounts.c.trangThai=='ACTIVE').order_by(accounts.c.hoTen)
        return [dict(row) for row in self.c.execute(query).mappings()]

    def courier_id(self,d):
        courier=number(d.get('courierId'),1)
        check(any(c['id']==courier for c in self.active_couriers()),'Hãy chọn tài khoản người giao đang hoạt động.')
        return courier

    def assigned_courier(self,shipment):
        self.role('COURIER')
        check(shipment and shipment['nguoiGiaoId']==self.u['id'],'Vận đơn chưa được giao cho bạn.',403)

    def order_action(self,action,d):
        o=self.one('DonHang',number(d.get('id'),1));lines=self.rows('ChiTietDonHang',T['ChiTietDonHang'].c.donId==o['id']);cancels=self.rows('YeuCauHuy',T['YeuCauHuy'].c.donId==o['id']);cancel=cancels[-1] if cancels else None
        vans=self.rows('VanDon',T['VanDon'].c.donId==o['id'])
        shipment=vans[0] if vans else None
        if action=='assignCourier':
            self.role('WAREHOUSE')
            check(shipment and o['trangThaiDon'] in ('HANDED','SHIPPING','EXCEPTION'),'Chỉ phân công kiện đang chờ giao hoặc giao lại.')
            courier=self.courier_id(d)
            self.edit('VanDon',shipment['id'],nguoiGiaoId=courier)
            self.history(o,o['trangThaiDon'],'Phân công giao hàng cho '+self.one('TaiKhoan',courier)['hoTen'])
            return {}
        if action=='remitCOD':
            check(o['phuongThucThanhToan']=='COD','Chỉ gửi bảng kê cho đơn COD.')
            self.assigned_courier(shipment)
            check(o['trangThaiDon']=='DELIVERED' and o['trangThaiThanhToan']=='UNPAID','Chỉ gửi bảng kê cho đơn đã giao đang chờ đối soát.')
            amount=number(d.get('amount'))
            reference=shipment['maKeCOD'] or code('LS-COD-')
            self.edit('VanDon',shipment['id'],tienChuyenCOD=amount,maKeCOD=reference)
            return {'reference':reference}
        if action=='cancelOrder':
            self.own(o,d);check(o['trangThaiDon'] in ('PENDING','CONFIRMED','PACKING','PACKED'),'Đơn đã bàn giao hoặc đang ngoại lệ, không thể hủy trực tiếp.');check(not cancel or cancel['trangThai']=='REJECTED','Yêu cầu hủy đã tồn tại.');reason=required(d.get('reason'),'lý do hủy',2000)
            self.insert('YeuCauHuy',donId=o['id'],lyDo=reason,trangThai='REQUESTED',taoLuc=now())
            if o['trangThaiDon']=='PENDING':self.cancel(o,reason)
            else:self.history(o,o['trangThaiDon'],'Yêu cầu hủy: '+reason)
        elif action=='approveCancel':
            self.role('SALES');check(cancel and cancel['trangThai']=='REQUESTED','Không có yêu cầu chờ duyệt.');check(o['trangThaiDon'] in ('CONFIRMED','PACKING','PACKED'),'Đơn không thể hủy.')
            if d.get('reject'):self.edit('YeuCauHuy',cancel['id'],trangThai='REJECTED',lyDoQuyetDinh=required(d.get('reason'),'lý do'),nguoiDuyetId=self.u['id'],duyetLuc=now())
            else:self.edit('YeuCauHuy',cancel['id'],trangThai='WAIT_WAREHOUSE',nguoiDuyetId=self.u['id'],duyetLuc=now());self.history(o,o['trangThaiDon'],'Chờ kho xác nhận dừng xuất')
        elif action=='stopPacking':self.role('WAREHOUSE');check(cancel and cancel['trangThai']=='WAIT_WAREHOUSE','Không có yêu cầu dừng kho.');self.cancel(o,'Kho xác nhận dừng xuất hàng')
        elif action=='orderIssue':
            self.role('SALES','WAREHOUSE');check(o['trangThaiDon'] in ('PENDING','CONFIRMED','PACKING','PACKED'),'Chỉ báo ngoại lệ trước bàn giao.');check(not cancel or cancel['trangThai']=='REJECTED','Đang có yêu cầu hủy.');note=required(d.get('note'),'nội dung ngoại lệ');self.edit('DonHang',o['id'],trangThaiTruocNgoaiLe=o['trangThaiDon'],lyDoNgoaiLe=note);self.history(o,'HOLD',note)
        elif action=='resolveIssue':
            self.role('SALES');check(o['trangThaiDon']=='HOLD','Không có ngoại lệ chờ xử lý.');note=required(d.get('note'),'kết quả xử lý')
            if d.get('reject'):
                if o['trangThaiTruocNgoaiLe'] in ('PENDING','CONFIRMED'):self.cancel(o,note)
                else:
                    check(not cancel or cancel['trangThai']=='REJECTED','Đã chờ kho dừng.');self.insert('YeuCauHuy',donId=o['id'],lyDo=note,trangThai='WAIT_WAREHOUSE',nguoiDuyetId=self.u['id'],duyetLuc=now(),taoLuc=now())
            else:check(not cancel or cancel['trangThai']=='REJECTED','Đang chờ kho dừng.');self.history(o,o['trangThaiTruocNgoaiLe'],'Đã xử lý ngoại lệ: '+note)
        else:
            transitions={'CONFIRMED':('PENDING','SALES'),'PACKING':('CONFIRMED','WAREHOUSE'),'PACKED':('PACKING','WAREHOUSE'),'HANDED':('PACKED','WAREHOUSE'),'SHIPPING':('HANDED','WAREHOUSE'),'DELIVERED':('SHIPPING','WAREHOUSE'),'EXCEPTION':('SHIPPING','WAREHOUSE'),'RETURNING':('EXCEPTION','WAREHOUSE'),'RETURNED':('RETURNING','WAREHOUSE')}
            status=d.get('status');rule=transitions.get(status);check(rule,'Trạng thái không hợp lệ.')
            if status in ('SHIPPING','DELIVERED','EXCEPTION','RETURNING') and shipment and shipment['nguoiGiaoId']:
                self.assigned_courier(shipment)
                if status=='DELIVERED':
                    check(number(d.get('collectedAmount'))==shipment['tienCOD'],'Số tiền thu của khách phải khớp số COD trên vận đơn.')
                if status=='EXCEPTION':required(d.get('note'),'lý do giao chưa thành công')
            else:self.role(rule[1])
            check(o['trangThaiDon']==rule[0] or status=='SHIPPING' and o['trangThaiDon']=='EXCEPTION','Không thể bỏ qua hoặc lùi trạng thái.');check(not cancel or cancel['trangThai']=='REJECTED','Đơn có yêu cầu hủy cần xử lý trước.')
            if status=='PACKED':
                checked=d.get('checked',[]);check(len(checked)==len(lines) and all(any(number(x.get('lineId'),1)==l['id'] and number(x.get('qty'),1)==l['soLuong'] for x in checked) for l in lines),'Cần đối chiếu đủ SKU và số lượng.')
                self.edit('DonHang',o['id'],soKien=number(d.get('packages'),1,100),trongLuongGram=number(d.get('weight'),1,1000000),daiCm=number(d.get('length'),1,500),rongCm=number(d.get('width'),1,500),caoCm=number(d.get('height'),1,500))
            if status=='HANDED':
                check(not demo.enabled() or shipment,'Tạo vận đơn trước khi xác nhận bàn giao.')
                provider=self.one('DonViVanChuyen',shipment['donViVanChuyenId'])['ten'] if shipment else required(d.get('provider'),'đơn vị giao',200);tracking=shipment['trackingNumber'] if shipment else required(d.get('trackingCode'),'mã vận đơn',100);providers=self.rows('DonViVanChuyen',T['DonViVanChuyen'].c.ten==provider);pid=providers[0]['id'] if providers else self.insert('DonViVanChuyen',ma=code('DV'),ten=provider,trangThai='ACTIVE')
                check(shipment or not self.rows('VanDon',and_(T['VanDon'].c.donViVanChuyenId==pid,T['VanDon'].c.trackingNumber==tracking)),'Mã vận đơn đã tồn tại.')
                courier=self.courier_id(d) if d.get('courierId') else None
                if not shipment:self.insert('VanDon',donId=o['id'],donViVanChuyenId=pid,nguoiGiaoId=courier,trackingNumber=tracking,trangThai=status,tienCOD=o['tongThanhToan'] if o['phuongThucThanhToan']=='COD' else 0,phiGiaoHang=o['phiGiao'],taoLuc=now())
                if shipment and courier:self.edit('VanDon',shipment['id'],nguoiGiaoId=courier)
                changes=[]
                for l in lines:
                    v=self.one('TonKho',l['bienTheId']);self.edit('TonKho',l['bienTheId'],tonThucTe=v['tonThucTe']-l['soLuong'],tonDaGiu=v['tonDaGiu']-l['soLuong']);changes.append(dict(variantId=l['bienTheId'],lineId=l['id'],qty=l['soLuong'],delta=-l['soLuong'],reserved=-l['soLuong']))
                self.movement('XUAT',changes,o['maDon'],oid=o['id']);self.edit('DonHang',o['id'],daNhaTon=True,banGiaoLuc=now())
            if status=='RETURNED':
                _, receipt_note=self.inspect(lines,d,order=o)
                d={**d,'note':receipt_note}
            if status=='DELIVERED':
                self.edit('DonHang',o['id'],giaoLuc=now())
                if o['tongThanhToan']==0:self.edit('DonHang',o['id'],trangThaiThanhToan='PAID')
            vans=self.rows('VanDon',T['VanDon'].c.donId==o['id'])
            if vans:
                self.edit('VanDon',vans[0]['id'],trangThai=status,dongBoGanNhatLuc=now(),mocSuKienHienTaiLuc=now());self.insert('LichSuVanChuyen',vanDonId=vans[0]['id'],maSuKien=d.get('eventId') if demo.enabled() and d.get('_demo') else token(),trangThaiHang=status,trangThaiChuan=status,suKienLuc=now(),nhanLuc=now(),noiDung=string(d.get('note'),2000))
            self.history(o,status,string(d.get('note')) or STATES[status]);self.notify(o['taiKhoanId'],f"Đơn {o['maDon']}: {STATES[status]}")
        return {}

    def inspect(self,lines,d,order=None,returned=None):
        received=d.get('lines',[]);check(isinstance(received,list) and len(received)==len(lines) and len({x.get('lineId') for x in received})==len(lines),'Nhập đủ các dòng kiểm nhận.');changes=[]
        for l in lines:
            line_id=l['id'] if order else l['dongDonId'];q=next((x for x in received if number(x.get('lineId'),1)==line_id),None);check(q,'Thiếu dòng kiểm nhận.');good=number(q.get('good'));damaged=number(q.get('damaged'));quarantine=number(q.get('quarantine'));actual=good+damaged+quarantine;check(actual<=l['soLuong'],'Tổng thực nhận không được vượt số lượng dự kiến.');vid=l['bienTheId'] if order else self.one('ChiTietDonHang',line_id)['bienTheId'];v=self.one('TonKho',vid)
            self.edit('TonKho',vid,tonThucTe=v['tonThucTe']+good,tonHong=v['tonHong']+damaged,tonCachLy=v['tonCachLy']+quarantine)
            if returned:self.edit('ChiTietYeuCauDoiTra',l['id'],hangTot=good,hangHong=damaged,hangCachLy=quarantine)
            changes.append(dict(variantId=vid,lineId=line_id,qty=l['soLuong'],received=actual,good=good,damaged=damaged,quarantine=quarantine))
        missing=sum(l['qty']-l['received'] for l in changes)
        note=required(d.get('note'), 'biên bản chênh lệch', 1500) if missing else string(d.get('note'),1500) or 'Kiểm nhận hàng trả'
        if missing:
            note=f'{note} — Thiếu {missing} sản phẩm so với dự kiến.'
        self.movement('HANG_TRA',changes,order['maDon'] if order else returned['maYeuCau'],note,oid=order['id'] if order else returned['donId'],rid=returned['id'] if returned else None)
        if missing:
            for member in self.rows('TaiKhoanVaiTro',T['TaiKhoanVaiTro'].c.vaiTroMa=='SALES'):
                self.notify(member['taiKhoanId'],f'Cần xử lý kiểm nhận thiếu: {order["maDon"] if order else returned["maYeuCau"]}. {note}')
        return missing,note
    def return_history(self,rid,status,note=''):
        r=self.one('YeuCauDoiTra',rid);self.insert('LichSuYeuCauDoiTra',yeuCauId=rid,nguoiThaoTacId=self.u['id'] if self.u else None,trangThaiCu=r['trangThai'],trangThaiMoi=status,noiDung=note,taoLuc=now());self.edit('YeuCauDoiTra',rid,trangThai=status)
    def return_action(self,action,d):
        if action=='rejectRefund':
            self.role('ACCOUNTANT');r=self.one('DeNghiHoanTien',number(d.get('id'),1));check(r['trangThai']=='PENDING','Đề nghị đã xử lý.');note=required(d.get('note'),'lý do từ chối',2000);self.edit('DeNghiHoanTien',r['id'],trangThai='REJECTED',nguoiDuyetId=self.u['id'],duyetLuc=now(),lyDoQuyetDinh=note);self.return_history(r['yeuCauDoiTraId'],'INSPECTED','Kế toán từ chối đề nghị: '+note);return {}
        if action=='returnRequest':
            o=self.one('DonHang',number(d.get('id'),1));self.own(o,d);check(o['trangThaiDon']=='DELIVERED','Chỉ trả hàng với đơn đã giao.');check(o['giaoLuc'] and now()-o['giaoLuc']<=timedelta(days=o['soNgayDoiTraSnapshot']),'Đã quá thời hạn đổi trả.');lines=d.get('lines',[]);check(lines and len({x.get('lineId') for x in lines})==len(lines),'Chọn các dòng hàng cần trả.');urls=self.files(d.get('files',[]));rid=self.insert('YeuCauDoiTra',maYeuCau=code('DT'),donId=o['id'],lyDo=required(d.get('reason'),'lý do',2000),trangThai='REQUESTED',taoLuc=now())
            for line in lines:
                l=self.one('ChiTietDonHang',number(line.get('lineId'),1));check(l['donId']==o['id'],'Dòng hàng không thuộc đơn.');qty=number(line.get('qty'),1,l['soLuong']);valid={r['id'] for r in self.rows('YeuCauDoiTra',and_(T['YeuCauDoiTra'].c.donId==o['id'],T['YeuCauDoiTra'].c.trangThai.not_in(['REJECTED','CANCELLED'])))};used=sum(r['soLuong'] for r in self.rows('ChiTietYeuCauDoiTra',T['ChiTietYeuCauDoiTra'].c.dongDonId==l['id']) if r['yeuCauId'] in valid);check(qty+used<=l['soLuong'],'Số lượng trả vượt số đã mua.');net=int(l['donGiaSnapshot']*l['soLuong']-l['giamGiaPhanBo']);amount=net*(used+qty)//l['soLuong']-net*used//l['soLuong'];self.insert('ChiTietYeuCauDoiTra',yeuCauId=rid,dongDonId=l['id'],soLuong=qty,soTienDuocHoan=amount)
            for url in urls:
                f=self.one('TepTaiLen',url.rsplit('/',1)[1]);self.insert('TepYeuCauDoiTra',yeuCauId=rid,url=url,loaiTep=f['loaiTep'],dungLuongByte=f['dungLuong'])
            self.return_history(rid,'REQUESTED');return {'returnId':rid}
        if action=='refund':
            self.role('ACCOUNTANT');r=self.one('DeNghiHoanTien',number(d.get('id'),1));check(r['trangThai']=='PENDING','Đề nghị đã được xử lý.');paid,refunded=self.payment(r['donId']);check(refunded+r['soTien']<=paid,'Vượt khoản đã thu.');ref=required(d.get('reference'),'mã giao dịch',128);check(not self.rows('GiaoDichThanhToan',T['GiaoDichThanhToan'].c.maThamChieu==ref),'Mã giao dịch bị trùng.');urls=self.files(d.get('files',[]));self.insert('GiaoDichThanhToan',donId=r['donId'],giaoDichGocId=r['giaoDichThuGocId'],deNghiHoanId=r['id'],nguoiGhiNhanId=self.u['id'],loai='REFUND',maThamChieu=ref,maChungTuThuCong=ref,khoaChongLap=token(),soTien=r['soTien'],trangThai='SUCCESS',taoLuc=now(),hoanTatLuc=now());self.edit('DeNghiHoanTien',r['id'],trangThai='COMPLETED',nguoiDuyetId=self.u['id'],duyetLuc=now(),chungTuHoan=json.dumps(urls));self.return_history(r['yeuCauDoiTraId'],'REFUNDED');self.refresh_payment(r['donId']);return {}
        r=self.one('YeuCauDoiTra',number(d.get('id'),1));o=self.one('DonHang',r['donId'])
        if action=='returnDecision':
            self.role('SALES');check(r['trangThai']=='REQUESTED','Yêu cầu đã được xử lý.');note=required(d.get('note'),'hướng dẫn hoặc lý do',2000);self.edit('YeuCauDoiTra',r['id'],nguoiDuyetId=self.u['id'],duyetLuc=now(),lyDoQuyetDinh=note);self.return_history(r['id'],'REJECTED' if d.get('reject') else 'APPROVED',note);self.notify(o['taiKhoanId'],note)
        elif action=='inspectReturn':
            self.role('WAREHOUSE');check(r['trangThai']=='APPROVED','Yêu cầu chưa được duyệt hoặc đã kiểm nhận.');missing,note=self.inspect(self.rows('ChiTietYeuCauDoiTra',T['ChiTietYeuCauDoiTra'].c.yeuCauId==r['id']),d,returned=r)
            if missing:self.edit('YeuCauDoiTra',r['id'],lyDoQuyetDinh=note)
            self.return_history(r['id'],'INSPECTION_MISMATCH' if missing else 'INSPECTED',note)
        else:
            self.role('SALES');check(r['trangThai']=='INSPECTED','Cần kiểm nhận hàng trước.');check(not self.rows('DeNghiHoanTien',and_(T['DeNghiHoanTien'].c.yeuCauDoiTraId==r['id'],T['DeNghiHoanTien'].c.trangThai!='REJECTED')),'Đã có đề nghị hoàn.');amount=sum(l['soTienDuocHoan'] or 0 for l in self.rows('ChiTietYeuCauDoiTra',T['ChiTietYeuCauDoiTra'].c.yeuCauId==r['id']));paid,refunded=self.payment(o['id']);held=sum(x['soTien'] for x in self.rows('DeNghiHoanTien',and_(T['DeNghiHoanTien'].c.donId==o['id'],T['DeNghiHoanTien'].c.trangThai=='PENDING')));check(amount>0 and amount+held+refunded<=paid,'COD chưa đối soát hoặc đề nghị vượt khoản đã thu.');original=self.rows('GiaoDichThanhToan',and_(T['GiaoDichThanhToan'].c.donId==o['id'],T['GiaoDichThanhToan'].c.loai.in_(['COD_COLLECTION','ONLINE']),T['GiaoDichThanhToan'].c.trangThai=='SUCCESS'))[0];self.insert('DeNghiHoanTien',maDeNghi=code('HT'),donId=o['id'],giaoDichThuGocId=original['id'],yeuCauDoiTraId=r['id'],nguon='RETURN',lyDo=r['lyDo'],soTien=amount,phuongThucHoan='MANUAL',thongTinNhanHoan=required(d.get('note'),'thông tin người nhận hoàn',1000),trangThai='PENDING',maYeuCauHoan=token(),taoLuc=now());self.return_history(r['id'],'REFUND_PENDING')
        return {}

    def cod(self,action,d):
        self.role('ACCOUNTANT');rows=d.get('rows',[]);check(isinstance(rows,list) and 0<len(rows)<=500,'Nhập từ 1 đến 500 dòng.');result=[];refs=set();tracks=set()
        for line in rows:
            provider=required(line.get('provider'),'đơn vị giao',200);tracking=required(line.get('trackingCode'),'mã vận đơn',100);amount=number(line.get('amount'),0);ref=required(line.get('reference'),'mã đối soát',128);providers=self.rows('DonViVanChuyen',T['DonViVanChuyen'].c.ten==provider);vans=self.rows('VanDon',and_(T['VanDon'].c.trackingNumber==tracking,T['VanDon'].c.donViVanChuyenId==providers[0]['id'])) if providers else [];o=self.one('DonHang',vans[0]['donId']) if vans else None
            shipment=vans[0] if vans else None
            if ref.casefold() in refs or (shipment and shipment['id'] in tracks):status='DUPLICATE'
            elif not o:status='NOT_FOUND'
            elif o['phuongThucThanhToan']!='COD':status='NOT_COD'
            elif o['trangThaiThanhToan']!='UNPAID':status='ALREADY'
            elif o['trangThaiDon']!='DELIVERED':status='NOT_DELIVERED'
            elif shipment['nguoiGiaoId'] and not shipment['maKeCOD']:status='NOT_REMITTED'
            elif shipment['nguoiGiaoId'] and ref!=shipment['maKeCOD']:status='WRONG_REFERENCE'
            elif amount!=o['tongThanhToan'] or (shipment['nguoiGiaoId'] and amount!=shipment['tienChuyenCOD']):status='MISMATCH'
            elif self.rows('GiaoDichThanhToan',T['GiaoDichThanhToan'].c.maThamChieu==ref):status='DUPLICATE'
            else:status='MATCH'
            refs.add(ref.casefold())
            if shipment:tracks.add(shipment['id'])
            result.append(dict(provider=provider,trackingCode=tracking,amount=amount,reference=ref,orderId=o['id'] if o else None,orderCode=o['maDon'] if o else None,status=status))
        if action=='codConfirm':
            check(all(r['status']=='MATCH' for r in result),'Bảng có dòng chưa khớp. Chỉ xác nhận các dòng khớp.')
            for r in result:
                self.insert('GiaoDichThanhToan',donId=r['orderId'],nguoiGhiNhanId=self.u['id'],loai='COD_COLLECTION',maThamChieu=r['reference'],khoaChongLap=token(),soTien=r['amount'],trangThai='SUCCESS',taoLuc=now(),hoanTatLuc=now())
                self.refresh_payment(r['orderId'])
                order=self.one('DonHang',r['orderId'])
                self.notify(order['taiKhoanId'],f"Đơn {order['maDon']} đã thanh toán COD.")
        return {'rows':result}

    def admin_action(self,action,d):
        self.role('ADMIN');result={};pk=number(d['id'],1) if d.get('id') else None
        if action=='config':
            vals={k:required(d.get(k),k,500) for k in ('name','phone','email','address')};vals.update({k:number(d.get(k),1 if k=='returnDays' else 0,60 if k=='returnDays' else 10**9) for k in ('shippingFee','freeShippingAt','returnDays','lowStock')})
            for k,v in vals.items():self.edit('ThamSoCauHinh',k,giaTri=json.dumps(v,ensure_ascii=False),capNhatBoiId=self.u['id'],capNhatLuc=now())
            return {}
        if action=='saveAccount':
            rs=d.get('roles',[]);check(rs and isinstance(rs,list) and all(r in ROLES for r in rs),'Vai trò không hợp lệ.');check(not ('ADMIN' in rs and 'ACCOUNTANT' in rs),'Không gán quản trị và kế toán cùng tài khoản.')
            old=self.one('TaiKhoan',pk) if pk else None
            if old and any(r['vaiTroMa']=='ADMIN' for r in self.rows('TaiKhoanVaiTro',T['TaiKhoanVaiTro'].c.taiKhoanId==pk)) and ('ADMIN' not in rs or d.get('locked')):
                admins=self.rows('TaiKhoanVaiTro',T['TaiKhoanVaiTro'].c.vaiTroMa=='ADMIN');check(any(a['taiKhoanId']!=pk and self.one('TaiKhoan',a['taiKhoanId'])['trangThai']=='ACTIVE' for a in admins),'Không thể gỡ hoặc khóa quản trị hoạt động cuối cùng.')
            vals=dict(hoTen=required(d.get('name'),'họ tên',150),soDienThoai=phone(d.get('phone')),email=string(d.get('email'),254),trangThai='LOCKED' if d.get('locked') else 'ACTIVE')
            if not old or d.get('password'):
                pw=required(d.get('password'),'mật khẩu',128);check(len(pw)>=10,'Mật khẩu tối thiểu 10 ký tự.');recovery='HM-'+token();vals.update(matKhauHash=hash_password(pw),maKhoiPhucHash=digest(recovery),soLanSai=0,khoaDen=None);result['recovery']=recovery
            if pk:self.edit('TaiKhoan',pk,**vals);self.revoke(pk);self.remove('TaiKhoanVaiTro',T['TaiKhoanVaiTro'].c.taiKhoanId==pk)
            else:pk=self.insert('TaiKhoan',taoLuc=now(),**vals)
            for r in set(rs):self.insert('TaiKhoanVaiTro',taiKhoanId=pk,vaiTroMa=r)
            if self.u['id']==pk:self.u=None
            return result
        status='ACTIVE' if d.get('active',True) else 'HIDDEN'
        if action=='saveCategory':
            urls=self.files(d.get('images',[]));name='DanhMuc';vals=dict(ten=required(d.get('name'),'tên danh mục',200),moTa=string(d.get('description'),5000),anhDaiDien=urls[0] if urls else None,thuTu=number(d.get('sort',0),0,1000),trangThai=status,minhHoa=string(d.get('art') or 'tools',30))
        elif action=='saveProduct':
            category=self.one('DanhMuc',number(d.get('categoryId'),1))
            check(category['trangThai']=='ACTIVE','Danh mục đã ẩn. Hãy chọn danh mục đang hoạt động.')
            name='SanPham';vals=dict(danhMucId=number(d['categoryId'],1),ten=required(d.get('name'),'tên sản phẩm',250),moTa=required(d.get('description'),'mô tả',10000),trangThai=status,noiBat=bool(d.get('featured')),minhHoa=string(d.get('art') or 'notebook',30));urls=self.files(d.get('images',[]))
        elif action=='saveVariant':
            self.one('SanPham',number(d.get('productId'),1));name='BienThe';vals=dict(sanPhamId=number(d['productId'],1),sku=required(d.get('sku'),'SKU',100).upper(),thuocTinh=required(d.get('name'),'thuộc tính',1000),gia=number(d.get('price'),1,10**9),trangThai=status)
        else:
            kind=d.get('kind');check(kind in ('PERCENT','FIXED'),'Loại giảm không hợp lệ.')
            try:start=datetime.strptime(d['start'],'%Y-%m-%d')-timedelta(hours=7);end=datetime.strptime(d['end'],'%Y-%m-%d')+timedelta(days=1,hours=-7)
            except (ValueError,KeyError):raise Fault('Ngày không hợp lệ.')
            check(end>start,'Khoảng ngày không hợp lệ.');name='KhuyenMai';vals=dict(maCode=required(d.get('code'),'mã giảm giá',50).upper(),loaiGiam=kind,giaTriGiam=number(d.get('value'),1,100 if kind=='PERCENT' else 10**9),mucGiamToiDa=number(d.get('cap',0)) or None,giaTriDonToiThieu=number(d.get('min',0)),batDau=start,ketThuc=end,gioiHanTong=number(d.get('limit'),1,10**6),gioiHanMoiTaiKhoan=number(d.get('perUser',0),0,1000) or None,trangThai=status)
        if pk:self.one(name,pk);self.edit(name,pk,**vals)
        else:pk=self.insert(name,**vals)
        if name=='SanPham':
            self.remove('AnhSanPham',T['AnhSanPham'].c.sanPhamId==pk)
            for i,url in enumerate(urls):self.insert('AnhSanPham',sanPhamId=pk,url=url,thuTu=i)
        if name=='BienThe' and not self.one('TonKho',pk,False):self.insert('TonKho',bienTheId=pk,tonThucTe=0,tonDaGiu=0,tonHong=0,tonCachLy=0)
        return {'id':pk}

    def stock_action(self,action,d):
        if action=='approveStock':
            self.role('ACCOUNTANT');m=self.one('PhieuKho',number(d.get('id'),1));check(m['loai']=='DIEU_CHINH' and m['trangThai']=='PENDING','Phiếu đã được xử lý.');check(m['nguoiLapId']!=self.u['id'],'Người lập không được tự duyệt.');note=required(d.get('note'),'lý do') if d.get('reject') else None
            if not d.get('reject'):
                for l in self.rows('ChiTietPhieuKho',T['ChiTietPhieuKho'].c.phieuId==m['id']):
                    v=self.one('TonKho',l['bienTheId']);check(v['tonThucTe']==l['tonTruoc'],'Tồn đã thay đổi, lập lại phiếu.',409);check(l['soDemKiemKe']>=v['tonDaGiu'],'Không giảm dưới lượng đang giữ.');self.edit('TonKho',l['bienTheId'],tonThucTe=l['soDemKiemKe'])
            self.edit('PhieuKho',m['id'],trangThai='REJECTED' if d.get('reject') else 'POSTED',nguoiDuyetId=self.u['id'],duyetLuc=now(),hoanTatLuc=None if d.get('reject') else now(),lyDo=(m['lyDo'] or '')+(' — '+note if note else ''));return {}
        self.role('WAREHOUSE');ls=d.get('lines',[]);check(ls and len(ls)<=500 and len({x.get('variantId') for x in ls})==len(ls),'Chọn các SKU không trùng.');adjust=action=='stockAdjust';kind='DIEU_CHINH' if adjust else 'NHAP';ref=required(d.get('reference'),'mã chứng từ',100);check(not self.rows('PhieuKho',and_(T['PhieuKho'].c.loai==kind,T['PhieuKho'].c.chungTu==ref)),'Mã chứng từ đã tồn tại.');changes=[]
        for l in ls:
            vid=number(l.get('variantId'),1);v=self.one('TonKho',vid);qty=number(l.get('qty'),0 if adjust else 1);changes.append(dict(variantId=vid,qty=qty,count=qty if adjust else None,before=v['tonThucTe'],delta=qty-v['tonThucTe'] if adjust else qty))
            if not adjust:self.edit('TonKho',vid,tonThucTe=v['tonThucTe']+qty)
        mid=self.movement(kind,changes,ref,required(d.get('reason'),'lý do / nhà cung cấp',2000),status='PENDING' if adjust else 'POSTED');return {'slipId':mid}
    def review_action(self,action,d):
        if action=='moderateReview':
            self.role('SALES');r=self.one('DanhGia',number(d.get('id'),1));check(d.get('status') in ('PUBLISHED','HIDDEN','REJECTED'),'Trạng thái không hợp lệ.');self.edit('DanhGia',r['id'],trangThai=d['status'],nguoiDuyetId=self.u['id'],duyetLuc=now(),phanHoiCuaHang=string(d.get('reply'),4000),phanHoiLuc=now());return {}
        self.user();o=self.one('DonHang',number(d.get('orderId'),1));check(o['taiKhoanId']==self.u['id'] and o['trangThaiDon']=='DELIVERED','Chỉ người mua đơn đã giao được đánh giá.');l=self.one('ChiTietDonHang',number(d.get('lineId'),1));check(l['donId']==o['id'],'Dòng hàng không thuộc đơn.');check(not self.rows('DanhGia',T['DanhGia'].c.dongDonId==l['id']),'Dòng hàng đã được đánh giá.');urls=self.files(d.get('files',[]));rid=self.insert('DanhGia',dongDonId=l['id'],tacGiaId=self.u['id'],soSao=number(d.get('rating'),1,5),noiDung=required(d.get('text'),'đánh giá',4000),trangThai='PENDING',taoLuc=now())
        for url in urls:
            f=self.one('TepTaiLen',url.rsplit('/',1)[1]);self.insert('TepDanhGia',danhGiaId=rid,url=url,loaiTep=f['loaiTep'],dungLuongByte=f['dungLuong'])
        return {}
    def ticket_action(self,action,d):
        is_staff=self.u and 'SALES' in self.u['roles']
        if action=='ticket':
            self.rate('ticket');p=phone(d.get('phone'));oid=None
            if d.get('orderCode'):
                os=self.rows('DonHang',and_(T['DonHang'].c.maDon==string(d['orderCode']).upper(),T['DonHang'].c.soDienThoaiNhan==p));check(os,'Mã đơn và số điện thoại không khớp.');oid=os[0]['id']
            tid=self.insert('YeuCauHoTro',maYeuCau=code('HT'),donId=oid,chuDe=required(d.get('topic'),'chủ đề',200),phanLoai=string(d.get('topic'),100),thongTinLienHe=p,trangThai='OPEN',taoLuc=now(),capNhatLuc=now(),taiKhoanId=self.u['id'] if self.u else None,maPhienKhach=self.ctx['hash'],tenKhach=required(d.get('name'),'họ tên',150));self.message(tid,d,False);return {'ticketId':tid}
        if action=='ticketLookup':
            self.rate('ticketLookup');ts=self.rows('YeuCauHoTro',and_(T['YeuCauHoTro'].c.maYeuCau==string(d.get('code')).upper(),T['YeuCauHoTro'].c.thongTinLienHe==string(d.get('phone'))));check(ts,'Không tìm thấy yêu cầu.',404);return {'ticket':self.ticket_view(ts[0])}
        t=self.one('YeuCauHoTro',number(d.get('id'),1));check(is_staff or self.u and t['taiKhoanId']==self.u['id'] or t['maPhienKhach']==self.ctx['hash'] or d.get('code')==t['maYeuCau'] and d.get('phone')==t['thongTinLienHe'],'Không có quyền truy cập yêu cầu.',403)
        if action=='ticketMessage':check(t['trangThai']!='CLOSED','Yêu cầu đã đóng. Mở lại trước.');self.message(t['id'],d,bool(is_staff));self.edit('YeuCauHoTro',t['id'],trangThai='ANSWERED' if is_staff else 'OPEN',capNhatLuc=now())
        else:
            status=d.get('status');check(status in ('OPEN','IN_PROGRESS','CLOSED'),'Trạng thái không hợp lệ.')
            if status!='OPEN' or 'assignedTo' in d or 'topic' in d:self.role('SALES')
            vals=dict(trangThai=status,capNhatLuc=now())
            if 'assignedTo' in d:
                aid=number(d['assignedTo'],1) if d['assignedTo'] else None
                if aid:check(self.one('TaiKhoan',aid)['trangThai']=='ACTIVE' and self.rows('TaiKhoanVaiTro',and_(T['TaiKhoanVaiTro'].c.taiKhoanId==aid,T['TaiKhoanVaiTro'].c.vaiTroMa=='SALES')),'Người phụ trách không hợp lệ.')
                vals['nguoiXuLyId']=aid
            if d.get('topic'):vals['phanLoai']=string(d['topic'],100)
            self.edit('YeuCauHoTro',t['id'],**vals)
        return {}
    def message(self,tid,d,is_staff):
        urls=self.files(d.get('files',[]));content=required(d.get('text'),'nội dung',4000)
        self.insert('TinNhanHoTro',yeuCauId=tid,nguoiGuiId=self.u['id'] if self.u else None,loaiNguoiGui='STAFF' if is_staff else 'CUSTOMER',noiDung=json.dumps({'text':content,'files':urls},ensure_ascii=False),taoLuc=now(),tenNguoiGui=self.u['hoTen'] if self.u else self.one('YeuCauHoTro',tid)['tenKhach'])

    def account_view(self,a):
        aid=a['id'];return dict(id=aid,name=a['hoTen'],phone=a['soDienThoai'],email=a['email'],roles=[r['vaiTroMa'] for r in self.rows('TaiKhoanVaiTro',T['TaiKhoanVaiTro'].c.taiKhoanId==aid)],locked=a['trangThai']!='ACTIVE',addresses=[dict(id=r['id'],name=r['tenNguoiNhan'],phone=r['soDienThoai'],address=r['diaChiDayDu'],default=r['macDinh']) for r in self.rows('DiaChi',T['DiaChi'].c.taiKhoanId==aid)],wishlist=[r['sanPhamId'] for r in self.rows('YeuThich',T['YeuThich'].c.taiKhoanId==aid)])
    def order_view(self,o):
        lines=[]
        for l in self.rows('ChiTietDonHang',T['ChiTietDonHang'].c.donId==o['id']):
            v=self.one('BienThe',l['bienTheId']);p=self.one('SanPham',v['sanPhamId']);lines.append(dict(id=l['id'],variantId=v['id'],productId=p['id'],name=l['tenSanPhamSnapshot'],variant=l['thuocTinhSnapshot'],sku=l['skuSnapshot'],qty=l['soLuong'],price=int(l['donGiaSnapshot']),discount=int(l['giamGiaPhanBo']),art=p['minhHoa']))
        paid,refunded=self.payment(o['id']);cs=self.rows('YeuCauHuy',T['YeuCauHuy'].c.donId==o['id']);vans=self.rows('VanDon',T['VanDon'].c.donId==o['id']);tracking=None
        if vans:
            v=vans[0];tracking=dict(provider=self.one('DonViVanChuyen',v['donViVanChuyenId'])['ten'],code=v['trackingNumber'],events=[dict(status=r['trangThaiChuan'],at=iso(r['suKienLuc']),note=r['noiDung']) for r in self.rows('LichSuVanChuyen',T['LichSuVanChuyen'].c.vanDonId==v['id'])])
            tracking['courier']=self.one('TaiKhoan',v['nguoiGiaoId'])['hoTen'] if v['nguoiGiaoId'] else None
            if self.u and 'ACCOUNTANT' in self.u['roles'] and v['maKeCOD']:
                tracking['statement']=dict(provider=tracking['provider'],trackingCode=tracking['code'],amount=int(v['tienChuyenCOD']),reference=v['maKeCOD'])
        hs=[]
        for h in self.rows('LichSuDonHang',T['LichSuDonHang'].c.donId==o['id']):hs.append(dict(id=h['id'],status=h['trangThaiMoi'],note=h['noiDung'],at=iso(h['taoLuc']),actor=self.one('TaiKhoan',h['nguoiThaoTacId'])['hoTen'] if h['nguoiThaoTacId'] else 'Khách hàng'))
        return dict(id=o['id'],code=o['maDon'],userId=o['taiKhoanId'],name=o['tenNguoiNhan'],phone=o['soDienThoaiNhan'],address=o['diaChiNhan'],note=o['ghiChu'],method=o['phuongThucThanhToan'],paymentDeadline=iso(o['hanThanhToan']),status=o['trangThaiDon'],paymentStatus=o['trangThaiThanhToan'],subtotal=int(o['tienHang']),discount=int(o['tienGiam']),shipping=int(o['phiGiao']),total=int(o['tongThanhToan']),collected=paid,refunded=refunded,returnDays=o['soNgayDoiTraSnapshot'],createdAt=iso(o['taoLuc']),deliveredAt=iso(o['giaoLuc']),lines=lines,history=hs,tracking=tracking,cancel=dict(status=cs[-1]['trangThai'],reason=cs[-1]['lyDo']) if cs else None)
    def deliveries(self):
        packages=[]
        for v in self.rows('VanDon',T['VanDon'].c.nguoiGiaoId==self.u['id']):
            o=self.one('DonHang',v['donId'])
            packages.append(dict(id=o['id'],code=o['maDon'],status=o['trangThaiDon'],paymentStatus=o['trangThaiThanhToan'],
                                 name=o['tenNguoiNhan'],phone=o['soDienThoaiNhan'],address=o['diaChiNhan'],note=o['ghiChu'],
                                 trackingCode=v['trackingNumber'],total=int(v['tienCOD']),reference=v['maKeCOD'],
                                 remitted=int(v['tienChuyenCOD']) if v['tienChuyenCOD'] is not None else None))
        return packages

    def return_views(self):
        out=[]
        for r in self.rows('YeuCauDoiTra'):
            lines=[]
            for l in self.rows('ChiTietYeuCauDoiTra',T['ChiTietYeuCauDoiTra'].c.yeuCauId==r['id']):
                ol=self.one('ChiTietDonHang',l['dongDonId']);lines.append(dict(lineId=ol['id'],variantId=ol['bienTheId'],name=ol['tenSanPhamSnapshot'],qty=l['soLuong'],amount=int(l['soTienDuocHoan'] or 0),good=l['hangTot'],damaged=l['hangHong'],quarantine=l['hangCachLy']))
            out.append(dict(id=r['id'],code=r['maYeuCau'],orderId=r['donId'],reason=r['lyDo'],status=r['trangThai'],note=r['lyDoQuyetDinh'],at=iso(r['taoLuc']),amount=sum(l['amount'] for l in lines),lines=lines,files=[f['url'] for f in self.rows('TepYeuCauDoiTra',T['TepYeuCauDoiTra'].c.yeuCauId==r['id'])]))
        return out
    def ticket_view(self,t):
        messages=[]
        for m in self.rows('TinNhanHoTro',T['TinNhanHoTro'].c.yeuCauId==t['id']):
            try:body=json.loads(m['noiDung'])
            except ValueError:body={'text':m['noiDung'],'files':[]}
            messages.append(dict(id=m['id'],text=body['text'],files=body['files'],sender=m['tenNguoiGui'],staff=m['loaiNguoiGui']=='STAFF',at=iso(m['taoLuc'])))
        return dict(id=t['id'],code=t['maYeuCau'],name=t['tenKhach'],phone=t['thongTinLienHe'],topic=t['phanLoai'] or t['chuDe'],status=t['trangThai'],assignedTo=t['nguoiXuLyId'],orderId=t['donId'],at=iso(t['taoLuc']),messages=messages)
    def view(self):
        self.u=None;self.authenticate();uid=self.u['id'] if self.u else None;has=lambda *rs:bool(self.u and set(rs)&set(self.u['roles']))
        cats=[dict(id=r['id'],name=r['ten'],description=r['moTa'],images=[r['anhDaiDien']] if r['anhDaiDien'] else [],sort=r['thuTu'],art=r['minhHoa'],active=r['trangThai']=='ACTIVE') for r in self.rows('DanhMuc')]
        products=[dict(id=r['id'],name=r['ten'],description=r['moTa'],categoryId=r['danhMucId'],featured=r['noiBat'],art=r['minhHoa'],active=r['trangThai']=='ACTIVE',images=[a['url'] for a in sorted(self.rows('AnhSanPham',T['AnhSanPham'].c.sanPhamId==r['id']),key=lambda x:x['thuTu'])]) for r in self.rows('SanPham')]
        variants=[]
        for v in self.rows('BienThe'):
            st=self.one('TonKho',v['id']);variants.append(dict(id=v['id'],productId=v['sanPhamId'],sku=v['sku'],name=v['thuocTinh'],price=int(v['gia']),active=v['trangThai']=='ACTIVE',physical=st['tonThucTe'],reserved=st['tonDaGiu'],damaged=st['tonHong'],quarantine=st['tonCachLy'],available=st['tonThucTe']-st['tonDaGiu']))
        coupons=[dict(id=r['id'],code=r['maCode'],kind=r['loaiGiam'],value=int(r['giaTriGiam']),cap=int(r['mucGiamToiDa'] or 0),min=int(r['giaTriDonToiThieu']),limit=r['gioiHanTong'],perUser=r['gioiHanMoiTaiKhoan'] or 0,start=(r['batDau']+timedelta(hours=7)).date().isoformat(),end=(r['ketThuc']+timedelta(hours=7)-timedelta(seconds=1)).date().isoformat(),active=r['trangThai']=='ACTIVE') for r in self.rows('KhuyenMai')]
        reviews=[]
        for r in self.rows('DanhGia'):
            l=self.one('ChiTietDonHang',r['dongDonId']);v=self.one('BienThe',l['bienTheId']);reviews.append(dict(id=r['id'],userId=r['tacGiaId'],name=self.one('TaiKhoan',r['tacGiaId'])['hoTen'],productId=v['sanPhamId'],orderId=l['donId'],lineId=l['id'],rating=r['soSao'],text=r['noiDung'],status=r['trangThai'],reply=r['phanHoiCuaHang'],at=iso(r['taoLuc']),files=[f['url'] for f in self.rows('TepDanhGia',T['TepDanhGia'].c.danhGiaId==r['id'])]))
        own_rows=self.rows('DonHang',or_(T['DonHang'].c.taiKhoanId==uid if uid else text('1=0'),and_(T['DonHang'].c.taiKhoanId.is_(None),T['DonHang'].c.maPhienKhach==self.ctx['hash'])))
        own_orders=[self.order_view(o) for o in own_rows];returns=self.return_views();tickets=self.rows('YeuCauHoTro');cid=self.cart();active_ids={p['id'] for p in products if p['active'] and any(c['id']==p['categoryId'] and c['active'] for c in cats)}
        out=dict(demoGateways=demo.enabled() and self.ctx['local'],config=self.cfg(),needsSetup=not self.rows('TaiKhoanVaiTro',T['TaiKhoanVaiTro'].c.vaiTroMa=='ADMIN'),user=self.account_view(self.u) if self.u else None,categories=sorted([c for c in cats if c['active']],key=lambda x:x['sort']),products=[p for p in products if p['id'] in active_ids],variants=[{k:v for k,v in r.items() if k not in ('physical','reserved','damaged','quarantine')} for r in variants if r['active'] and r['productId'] in active_ids],coupons=[c for c in coupons if c['active']],reviews=[{k:v for k,v in r.items() if k not in ('userId','orderId','lineId')} for r in reviews if r['status']=='PUBLISHED'],myReviews=[r for r in reviews if uid and r['userId']==uid],cart=[dict(variantId=r['bienTheId'],qty=r['soLuong']) for r in self.rows('ChiTietGioHang',T['ChiTietGioHang'].c.gioId==cid)],orders=own_orders,returns=[r for r in returns if r['orderId'] in {o['id'] for o in own_orders}],tickets=[self.ticket_view(t) for t in tickets if uid and t['taiKhoanId']==uid or t['maPhienKhach']==self.ctx['hash']],notifications=[dict(id=r['id'],text=r['noiDung'],read=r['trangThai']=='READ',at=iso(r['taoLuc'])) for r in self.rows('ThongBao',T['ThongBao'].c.taiKhoanNhanId==uid)] if uid else [],staff=None,roles=ROLES,states=STATES)
        if self.u and any(r!='CUSTOMER' for r in self.u['roles']):
            allorders=self.rows('DonHang');payments=[dict(id=p['id'],orderId=p['donId'],type='COD' if p['loai']=='COD_COLLECTION' else p['loai'],amount=int(p['soTien']),reference=p['maThamChieu'],at=iso(p['taoLuc'])) for p in self.rows('GiaoDichThanhToan') if p['trangThai']=='SUCCESS']
            inventory=[]
            for m in self.rows('PhieuKho'):
                inventory.append(dict(id=m['id'],code=m['maPhieu'],type=m['loai'],status=m['trangThai'],reason=m['lyDo'],reference=m['chungTu'],by=m['nguoiLapId'],at=iso(m['taoLuc']),lines=[dict(variantId=l['bienTheId'],qty=l['soDemKiemKe'] if l['soDemKiemKe'] is not None else l['soLuongThucNhan'],good=l['bienDongTonThucTe'],damaged=l['bienDongTonHong'],quarantine=l['bienDongTonCachLy'],before=l['tonTruoc']) for l in self.rows('ChiTietPhieuKho',T['ChiTietPhieuKho'].c.phieuId==m['id'])]))
            out['staff']=dict(products=products if has('ADMIN') else [],categories=cats if has('ADMIN') else [],variants=variants if has('ADMIN','WAREHOUSE','ACCOUNTANT') else [],coupons=coupons if has('ADMIN') else [],accounts=[self.account_view(a) for a in self.rows('TaiKhoan')] if has('ADMIN') else [],salesPeople=[dict(id=a['id'],name=a['hoTen']) for a in self.rows('TaiKhoan') if a['trangThai']=='ACTIVE' and self.rows('TaiKhoanVaiTro',and_(T['TaiKhoanVaiTro'].c.taiKhoanId==a['id'],T['TaiKhoanVaiTro'].c.vaiTroMa=='SALES'))] if has('SALES') else [],orders=[self.order_view(o) for o in allorders] if has('SALES','WAREHOUSE','ACCOUNTANT') else [],operations=[dict(id=o['id'],code=o['maDon'],status=o['trangThaiDon'],total=int(o['tongThanhToan']),createdAt=iso(o['taoLuc'])) for o in allorders] if has('ADMIN') else [],returns=returns if has('SALES','WAREHOUSE','ACCOUNTANT') else [],refunds=[dict(id=r['id'],returnId=r['yeuCauDoiTraId'],orderId=r['donId'],amount=int(r['soTien']),status=r['trangThai'],note=r['thongTinNhanHoan'],proof=json.loads(r['chungTuHoan'] or '[]'),decision=r['lyDoQuyetDinh'],at=iso(r['taoLuc'])) for r in self.rows('DeNghiHoanTien')] if has('SALES','ACCOUNTANT') else [],payments=payments if has('ACCOUNTANT') else [],inventory=inventory if has('WAREHOUSE','ACCOUNTANT') else [],reviews=reviews if has('SALES') else [],tickets=[self.ticket_view(t) for t in tickets] if has('SALES') else [],audit=[dict(id=r['id'],actor=self.one('TaiKhoan',r['nguoiThaoTacId'])['hoTen'] if r['nguoiThaoTacId'] else 'Khách',action=r['hanhDong'],entity=r['maDoiTuong'],at=iso(r['taoLuc'])) for r in self.rows('NhatKyHeThong')[-300:]][::-1] if has('ADMIN') else [])
            if has('WAREHOUSE'):out['staff']['couriers']=self.active_couriers()
            if has('COURIER'):out['staff']['deliveries']=self.deliveries()
        return out
