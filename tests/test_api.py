# TÁC DỤNG: Kiểm thử tích hợp toàn luồng (đăng ký, giỏ, đặt hàng, hủy, kho, giao, COD, đổi trả, hoàn tiền...)
#   trên một database test riêng HocMartFastAPI_Test_<ngẫu nhiên>, không đụng DB thật.
# GỬI ĐẾN / CHUYỂN TIẾP:
#   -> scripts/init_db.py : tạo DB test
#   -> app/main.py        : gọi /api/shop qua FastAPI TestClient (rồi tới app/service.py)
#   -> app/database.py    : đọc bảng để kiểm tra kết quả
"""Integration tests against an isolated SQL Server database, never production."""
import json,os,sys,unittest,secrets
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
os.environ['HOCMART_DATABASE']='HocMartFastAPI_Test_'+secrets.token_hex(4)
if os.environ.get('HOCMART_ODBC'):raise SystemExit('Unset HOCMART_ODBC before testing to guarantee an isolated test database.')
from fastapi.testclient import TestClient
from sqlalchemy import text
from app.main import app,engine
from app.database import metadata,tables as T,DB_NAME
from scripts.init_db import main as initialize

class Integration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):initialize()
    def client(self):return TestClient(app)
    def call(self,c,action=None,data=None,status=200):
        r=c.post('/api/shop',headers={'Origin':'http://testserver'},json={'action':action,'data':data or {}}) if action else c.get('/api/shop')
        self.assertEqual(r.status_code,status,r.text[:1500]);body=r.json();return body.get('result',{}),body.get('view',{})
    def test_account_recovery_and_cancel(self):
        c=self.client();r,v=self.call(c,'register',{'name':'Kiểm thử khôi phục','phone':'0912223333','password':'Initial-password-123'})
        recovery=r['recovery'];vid=v['variants'][0]['id'];self.call(c,'cart',{'variantId':vid,'qty':2});q,_=self.call(c,'quote',{'selected':[vid]});r,v=self.call(c,'checkout',dict(selected=[vid],signature=q['signature'],key=secrets.token_hex(10),name='An',phone='0912223333',address='Địa chỉ thử'))
        oid=r['orderId'];self.call(c,'cancelOrder',{'id':oid,'reason':'Đổi ý'});self.call(c,'cancelOrder',{'id':oid,'reason':'Lặp'},400)
        r,_=self.call(c,'resetPassword',{'phone':'0912223333','recovery':recovery,'password':'New-password-123'});self.assertNotEqual(r['recovery'],recovery)
        self.call(c,'resetPassword',{'phone':'0912223333','recovery':recovery,'password':'Other-password-123'},400)
        self.call(c,'login',{'phone':'0912223333','password':'Initial-password-123'},401);_,v=self.call(c,'login',{'phone':'0912223333','password':'New-password-123'});self.assertEqual(v['user']['phone'],'0912223333')
        with engine.connect() as db:
            saved=db.execute(text("SELECT matKhauHash FROM TaiKhoan WHERE soDienThoai='0912223333'")).scalar();self.assertNotEqual(saved,'New-password-123')
    def test_complete_business_flow(self):
        admin,sales,warehouse,accountant,buyer,outsider,courier,other_courier=[self.client() for _ in range(8)]
        _,v=self.call(admin);self.assertTrue(v['needsSetup']);self.assertEqual(len(v['products']),8);self.assertEqual(engine.dialect.name,'mssql');self.assertEqual(len(metadata.tables),39)
        result,_=self.call(admin,'bootstrap',{'name':'Quản trị kiểm thử','phone':'0900000001','password':'Admin-'+secrets.token_hex(10)})
        self.assertTrue(result['recovery'])
        for c,role,p in [(sales,'SALES','0900000002'),(warehouse,'WAREHOUSE','0900000003'),(accountant,'ACCOUNTANT','0900000004'),(courier,'COURIER','0900000005'),(other_courier,'COURIER','0900000006')]:
            password='Test-'+secrets.token_hex(10);self.call(admin,'saveAccount',{'name':role,'phone':p,'password':password,'roles':[role]});self.call(c,'login',{'phone':p,'password':password})
        self.call(admin,'codPreview',{'rows':[]},403);self.call(warehouse,'saveProduct',{},403)
        _,v=self.call(buyer,'register',{'name':'Khách kiểm thử','phone':'0911111111','password':'Customer-12345','roles':['ADMIN']});self.assertEqual(v['user']['roles'],['CUSTOMER'])
        self.call(buyer,'address',{'name':'An','phone':'0911111111','address':'Địa chỉ A'});_,v=self.call(buyer,'address',{'name':'An','phone':'0911111111','address':'Địa chỉ B','default':True});self.assertEqual(sum(a['default'] for a in v['user']['addresses']),1)
        vid=v['variants'][0]['id'];self.call(buyer,'cart',{'variantId':vid,'qty':4});q,_=self.call(buyer,'quote',{'selected':[vid],'coupon':'CHAOBAN'});self.assertEqual(q['discount'],12800)
        self.call(buyer,'quote',{'method':'ONLINE'},400)
        payload=dict(selected=[vid],coupon='CHAOBAN',signature=q['signature'],key=secrets.token_hex(16),name='Khách kiểm thử',phone='0911111111',address='Địa chỉ kiểm thử')
        result,v=self.call(buyer,'checkout',payload);oid=result['orderId'];result,_=self.call(buyer,'checkout',payload);self.assertEqual(result['orderId'],oid);self.assertEqual(v['cart'],[])
        o=next(o for o in v['orders'] if o['id']==oid);lid=o['lines'][0]['id']
        self.call(outsider,'cancelOrder',{'id':oid,'reason':'Truy cập chéo'},403)
        self.call(sales,'orderStep',{'id':oid,'status':'CONFIRMED'});self.call(warehouse,'orderStep',{'id':oid,'status':'PACKING'});self.call(warehouse,'orderStep',{'id':oid,'status':'PACKED'},400)
        self.call(warehouse,'orderIssue',{'id':oid,'note':'Kiểm tra hàng'});self.call(sales,'resolveIssue',{'id':oid,'note':'Đã khắc phục'})
        self.call(warehouse,'orderStep',{'id':oid,'status':'PACKED','packages':1,'weight':500,'length':30,'width':20,'height':10,'checked':[{'lineId':lid,'qty':4}]})
        _,wv=self.call(warehouse,'orderStep',{'id':oid,'status':'HANDED','provider':'Giao nội bộ','trackingCode':'VD-TEST'});stock=next(v for v in wv['staff']['variants'] if v['id']==vid);self.assertEqual(stock['physical'],56);self.assertEqual(stock['reserved'],0)
        self.call(warehouse,'orderStep',{'id':oid,'status':'HANDED','provider':'Giao nội bộ','trackingCode':'VD-TEST'},400)
        courier_id=self.call(courier)[1]['user']['id']
        self.assertIn(courier_id,[c['id'] for c in wv['staff']['couriers']])
        self.call(warehouse,'assignCourier',{'id':oid,'courierId':courier_id})
        self.assertEqual(self.call(other_courier)[1]['staff']['deliveries'],[])
        self.assertEqual(self.call(courier)[1]['staff']['orders'],[])
        self.assertEqual(self.call(courier)[1]['staff']['deliveries'][0]['id'],oid)
        for unauthorized in (warehouse,other_courier,buyer):
            self.call(unauthorized,'orderStep',{'id':oid,'status':'SHIPPING'},403)
        self.call(courier,'remitCOD',{'id':oid,'amount':o['total']},400)
        self.call(courier,'orderStep',{'id':oid,'status':'DELIVERED','collectedAmount':o['total']},400)
        for status in ['SHIPPING','EXCEPTION','SHIPPING']:
            self.call(courier,'orderStep',{'id':oid,'status':status,'note':'Hẹn giao lại'})
        self.call(courier,'orderStep',{'id':oid,'status':'DELIVERED','collectedAmount':1},400)
        self.call(courier,'orderStep',{'id':oid,'status':'DELIVERED','collectedAmount':o['total']})
        self.call(courier,'orderStep',{'id':oid,'status':'DELIVERED','collectedAmount':o['total']},400)
        _,bv=self.call(buyer);o=next(o for o in bv['orders'] if o['id']==oid);self.assertEqual(o['paymentStatus'],'UNPAID')
        row=dict(provider='Giao nội bộ',trackingCode='VD-TEST',amount=o['total'],reference='COD-TEST')
        r,_=self.call(accountant,'codPreview',{'rows':[row]});self.assertEqual(r['rows'][0]['status'],'NOT_REMITTED')
        self.call(accountant,'codConfirm',{'rows':[row]},400)
        self.call(other_courier,'remitCOD',{'id':oid,'amount':o['total']},403)
        remit,_=self.call(courier,'remitCOD',{'id':oid,'amount':1})
        row['reference']=remit['reference']
        r,_=self.call(accountant,'codPreview',{'rows':[{**row,'amount':1}]});self.assertEqual(r['rows'][0]['status'],'MISMATCH')
        self.call(accountant,'codConfirm',{'rows':[row]},400)
        remit,_=self.call(courier,'remitCOD',{'id':oid,'amount':o['total']});self.assertEqual(remit['reference'],row['reference'])
        r,av=self.call(accountant,'codPreview',{'rows':[row]});self.assertEqual(r['rows'][0]['status'],'MATCH')
        self.assertEqual(next(x for x in av['staff']['orders'] if x['id']==oid)['tracking']['statement'],row)
        self.call(courier,'codConfirm',{'rows':[row]},403)
        result,_=self.call(buyer,'returnRequest',{'id':oid,'reason':'Lỗi giấy','lines':[{'lineId':lid,'qty':1}]});rid=result['returnId']
        self.call(sales,'returnDecision',{'id':rid,'note':'Gửi về cửa hàng'});self.call(warehouse,'inspectReturn',{'id':rid,'lines':[{'lineId':lid,'good':0,'damaged':1,'quarantine':0}]});self.call(sales,'proposeRefund',{'id':rid,'note':'Thông tin nhận tiền'},400)
        self.call(accountant,'codConfirm',{'rows':[row]});self.call(accountant,'codConfirm',{'rows':[row]},400);_,v=self.call(sales,'proposeRefund',{'id':rid,'note':'Tài khoản thử, không chuyển tiền'});refund=next(r for r in v['staff']['refunds'] if r['returnId']==rid);self.assertEqual(refund['amount'],28800)
        self.call(courier,'remitCOD',{'id':oid,'amount':1},400)
        self.assertEqual(next(x for x in self.call(buyer)[1]['orders'] if x['id']==oid)['paymentStatus'],'PAID')
        self.call(accountant,'rejectRefund',{'id':refund['id'],'note':'Cần bổ sung thông tin người nhận'});_,v=self.call(sales,'proposeRefund',{'id':rid,'note':'Thông tin nhận tiền đã xác minh'});refund=next(r for r in v['staff']['refunds'] if r['returnId']==rid and r['status']=='PENDING')
        self.call(accountant,'refund',{'id':refund['id'],'reference':'REF-TEST'});self.call(accountant,'refund',{'id':refund['id'],'reference':'REF2'},400)
        self.call(buyer,'review',{'orderId':oid,'lineId':lid,'rating':5,'text':'Sản phẩm tốt'});self.call(buyer,'review',{'orderId':oid,'lineId':lid,'rating':5,'text':'Trùng'},400)
        _,v=self.call(sales);review=next(r for r in v['staff']['reviews'] if r['orderId']==oid);self.call(sales,'moderateReview',{'id':review['id'],'status':'PUBLISHED','reply':'Cảm ơn bạn!'})
        result,v=self.call(buyer,'ticket',{'name':'An','phone':'0911111111','topic':'Kiểm thử','text':'Cần hỗ trợ','orderCode':o['code']});tid=result['ticketId'];self.call(sales,'ticketMessage',{'id':tid,'text':'Đã tiếp nhận'});self.call(sales,'ticketStatus',{'id':tid,'status':'CLOSED'});self.call(buyer,'ticketStatus',{'id':tid,'status':'OPEN'});self.call(buyer,'ticketStatus',{'id':tid,'status':'OPEN','assignedTo':1},403)
        self.assertEqual(buyer.post('/api/shop',headers={'Origin':'https://evil.invalid'},json={'action':'cart','data':{}}).status_code,403)
        # Real SQL Server competing reservations of the final two units.
        _,v=self.call(warehouse);last=v['staff']['variants'][-1]['id'];r,_=self.call(warehouse,'stockAdjust',{'reference':'KK-TEST','reason':'Kiểm kê','lines':[{'variantId':last,'qty':2}]});self.call(accountant,'approveStock',{'id':r['slipId']})
        a,b=self.client(),self.client();quotes=[]
        for c in (a,b):self.call(c);self.call(c,'cart',{'variantId':last,'qty':2});quotes.append(self.call(c,'quote',{'selected':[last]})[0])
        def order(pair):
            c,q=pair;return c.post('/api/shop',headers={'Origin':'http://testserver'},json={'action':'checkout','data':dict(selected=[last],signature=q['signature'],key=secrets.token_hex(10),name='Tranh chấp',phone='0911111111',address='Địa chỉ thử')})
        with ThreadPoolExecutor(2) as pool:responses=list(pool.map(order,zip((a,b),quotes)))
        self.assertEqual(sum(r.status_code==200 for r in responses),1,[r.text[:300] for r in responses])
        # DB constraints independently reject negative stock.
        with self.assertRaises(Exception):
            with engine.begin() as c:c.execute(T['TonKho'].update().where(T['TonKho'].c.bienTheId==last).values(tonThucTe=-1))
        # Image upload and authorization; only real metadata owners can attach.
        png=bytes.fromhex('89504e470d0a1a0a')+b'1234567890'
        r=buyer.post('/api/files',headers={'Origin':'http://testserver','Content-Type':'image/png'},content=png);self.assertEqual(r.status_code,200,r.text);url=r.json()['url'];self.assertEqual(buyer.get(url).status_code,200);self.assertEqual(outsider.get(url).status_code,403)
        self.assertEqual(courier.get(url).status_code,403)
        self.assertEqual(buyer.post('/api/files',headers={'Origin':'http://testserver','Content-Type':'image/png'},content=b'not-a-valid-file').status_code,400)
        _,v=self.call(admin);aid=v['user']['id'];self.call(admin,'saveAccount',{'id':aid,'name':'Admin','phone':'0900000001','roles':['CUSTOMER']},400)
        # A confirmed order retains its reservation until warehouse acknowledges the stop.
        self.call(buyer,'cart',{'variantId':vid,'qty':1})
        q,_=self.call(buyer,'quote',{'selected':[vid]})
        pending,_=self.call(buyer,'checkout',dict(selected=[vid],signature=q['signature'],key=secrets.token_hex(16),name='An',phone='0911111111',address='Địa chỉ thử'))
        cancelled_id=pending['orderId']
        self.call(sales,'orderStep',{'id':cancelled_id,'status':'CONFIRMED'})
        self.call(buyer,'cancelOrder',{'id':cancelled_id,'reason':'Đổi ý'})
        _,before=self.call(sales,'approveCancel',{'id':cancelled_id})
        cancelled=next(x for x in before['staff']['orders'] if x['id']==cancelled_id)
        self.assertEqual((cancelled['status'],cancelled['cancel']['status']),('CONFIRMED','WAIT_WAREHOUSE'))
        self.call(warehouse,'orderStep',{'id':cancelled_id,'status':'PACKING'},400)
        _,after=self.call(warehouse,'stopPacking',{'id':cancelled_id})
        self.assertEqual(next(x for x in after['staff']['orders'] if x['id']==cancelled_id)['status'],'CANCELLED')
        cat,_=self.call(admin,'saveCategory',{'name':'Danh mục ẩn kiểm thử','active':False})
        self.call(admin,'saveProduct',{'name':'Kiểm thử','description':'Mô tả','categoryId':cat['id']},400)
        r,_=self.call(buyer,'returnRequest',{'id':oid,'reason':'Kiểm thử thiếu','lines':[{'lineId':lid,'qty':1}]})
        short_id=r['returnId']
        self.call(sales,'returnDecision',{'id':short_id,'note':'Gửi về kho'})
        short={'id':short_id,'lines':[{'lineId':lid,'good':0,'damaged':0,'quarantine':0}]}
        self.call(warehouse,'inspectReturn',short,400)
        _,wv=self.call(warehouse,'inspectReturn',{**short,'note':'Kiện không có sản phẩm dự kiến'})
        self.assertEqual(next(x for x in wv['staff']['returns'] if x['id']==short_id)['status'],'INSPECTION_MISMATCH')
        self.call(sales,'proposeRefund',{'id':short_id,'note':'Không được hoàn khi chưa xử lý thiếu'},400)
        with engine.connect() as db:
            counts=db.execute(text('SELECT d.soLuongDuKien,d.soLuongThucNhan FROM ChiTietPhieuKho d JOIN PhieuKho p ON p.id=d.phieuId WHERE p.yeuCauDoiTraId=:rid'),{'rid':short_id}).one()
            self.assertEqual(tuple(counts),(1,0))
        print('PASS: relational SQL Server, RBAC, COD, inventory, returns/refunds, support, moderation, CSRF, concurrent checkout, uploads and DB constraints.')
        print('Test database retained:',DB_NAME)

if __name__=='__main__':unittest.main(verbosity=2)
