# TÁC DỤNG: Kiểm thử các luồng mô phỏng (OTP, thanh toán online, hãng vận chuyển) với HOCMART_DEMO_GATEWAYS=1
#   trên database test riêng.
# GỬI ĐẾN / CHUYỂN TIẾP:
#   -> scripts/init_db.py : tạo DB test
#   -> app/main.py        : gọi /api/shop qua TestClient -> app/service.py -> app/demo_integrations.py
import os
import secrets
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
assert not os.getenv('HOCMART_ODBC')
os.environ['HOCMART_DATABASE']='HocMartFastAPI_Test_'+secrets.token_hex(4)
os.environ['HOCMART_DEMO_GATEWAYS']='1'

from fastapi.testclient import TestClient
from app.main import app
from scripts.init_db import main
from app.database import DB_NAME

main()

def call(client, action, data, expected=200):
    response=client.post('/api/shop',headers={'Origin':'http://testserver'},
                         json={'action':action,'data':data})
    assert response.status_code==expected,(action,response.status_code,response.text[:500])
    return response.json()

admin=TestClient(app)
call(admin,'bootstrap',dict(name='Admin thử',phone='0900000011',password='AdminTest12345'))
staff={}
for role,phone in [('SALES','0900000012'),('WAREHOUSE','0900000013'),('ACCOUNTANT','0900000016'),('COURIER','0900000017')]:
    pw='DemoOnly'+secrets.token_hex(8)
    call(admin,'saveAccount',dict(name=role,phone=phone,password=pw,roles=[role]))
    staff[role]=TestClient(app)
    call(staff[role],'login',dict(phone=phone,password=pw))
buyer=TestClient(app)
identity=dict(name='Khách mô phỏng',phone='0900000014',password='CustomerTest123')
call(buyer,'register',identity,400)
def otp(purpose, data):
    challenge=call(buyer,'requestOtp',dict(phone=data['phone'],purpose=purpose))['result']
    wrong='000000' if challenge['demoCode']!='000000' else '000001'
    form={**data,'purpose':purpose,'challengeId':challenge['challengeId']}
    call(buyer,'verifyOtp',{**form,'otp':wrong},400)
    response=call(buyer,'verifyOtp',{**form,'otp':challenge['demoCode']})
    call(buyer,'verifyOtp',{**form,'otp':challenge['demoCode']},400)
    return response
otp('REGISTER',identity)
new_phone='0900000015'
otp('CHANGE_PHONE',dict(name=identity['name'],phone=new_phone,currentPassword=identity['password']))
otp('RESET',dict(phone=new_phone,password='ChangedTest1234'))
call(buyer,'login',dict(phone=new_phone,password='ChangedTest1234'))
print('OTP demo: register, change phone, reset, wrong OTP and replay passed')

sku=buyer.get('/api/shop').json()['view']['variants'][0]['id']
call(buyer,'cart',dict(variantId=sku,qty=1))
quote=call(buyer,'quote',dict(method='ONLINE',selected=[sku]))['result']
checkout=call(buyer,'checkout',dict(method='ONLINE',selected=[sku],signature=quote['signature'],
    key=secrets.token_hex(16),name='Khách mô phỏng',phone=new_phone,address='Địa chỉ thử'))
oid=checkout['result']['orderId']
assert next(o for o in checkout['view']['orders'] if o['id']==oid)['status']=='WAIT_PAYMENT'
call(staff['SALES'],'orderStep',dict(id=oid,status='CONFIRMED'),400)
for outcome in ('FAILED','SUCCESS'):
    ref=call(buyer,'startOnline',dict(id=oid))['result']['reference']
    args=dict(id=oid,reference=ref,outcome=outcome)
    assert call(buyer,'finishDemoPayment',args)['result']['status']==outcome
    assert call(buyer,'finishDemoPayment',args)['result']['status']==outcome
order=next(o for o in buyer.get('/api/shop').json()['view']['orders'] if o['id']==oid)
assert (order['status'],order['paymentStatus'],order['collected'])==('PENDING','PAID',quote['total'])
print('Payment demo: pending, blocked fulfillment, failure, retry, success and replay passed')

warehouse=staff['WAREHOUSE']
call(staff['SALES'],'orderStep',dict(id=oid,status='CONFIRMED'))
call(warehouse,'orderStep',dict(id=oid,status='PACKING'))
call(warehouse,'orderStep',dict(id=oid,status='PACKED',packages=1,weight=400,
    length=20,width=10,height=5,checked=[dict(lineId=order['lines'][0]['id'],qty=1)]))
call(warehouse,'orderStep',dict(id=oid,status='HANDED',provider='Thử',trackingCode='MANUAL'),400)
before=call(warehouse,'createDemoShipment',dict(id=oid))
ref=before['result']['trackingCode']
assert call(warehouse,'createDemoShipment',dict(id=oid))['result']['trackingCode']==ref
stock=lambda result:next(v for v in result['view']['staff']['variants'] if v['id']==sku)
after=call(warehouse,'orderStep',dict(id=oid,status='HANDED'))
assert stock(after)['physical']==stock(before)['physical']-1
assert stock(after)['reserved']==stock(before)['reserved']-1
event=dict(id=oid,status='SHIPPING',eventId=secrets.token_hex(8))
call(warehouse,'demoShippingEvent',event)
assert call(warehouse,'demoShippingEvent',event)['result']['duplicate']
call(warehouse,'demoShippingEvent',dict(id=oid,status='DELIVERED',eventId=secrets.token_hex(8)))
order=next(o for o in buyer.get('/api/shop').json()['view']['orders'] if o['id']==oid)
assert order['status']=='DELIVERED' and order['tracking']['code']==ref
cod=call(staff['ACCOUNTANT'],'codPreview',dict(rows=[dict(provider=order['tracking']['provider'],trackingCode=ref,amount=quote['total'],reference='ONLINE-TEST')]))
assert cod['result']['rows'][0]['status']=='NOT_COD'
print('Carrier demo: create, reuse, handover, stock, duplicate event and delivery passed')
print('TEST_DB='+DB_NAME)

courier=staff['COURIER']
courier_id=courier.get('/api/shop').json()['view']['user']['id']
call(buyer,'cart',dict(variantId=sku,qty=1))
q=call(buyer,'quote',dict(selected=[sku]))['result']
created=call(buyer,'checkout',dict(selected=[sku],signature=q['signature'],key=secrets.token_hex(16),
    name='Khách COD',phone=new_phone,address='Địa chỉ thử'))
cod_id=created['result']['orderId']
line=next(o for o in created['view']['orders'] if o['id']==cod_id)['lines'][0]['id']
call(staff['SALES'],'orderStep',dict(id=cod_id,status='CONFIRMED'))
call(warehouse,'orderStep',dict(id=cod_id,status='PACKING'))
call(warehouse,'orderStep',dict(id=cod_id,status='PACKED',packages=1,weight=400,
    length=20,width=10,height=5,checked=[dict(lineId=line,qty=1)]))
call(warehouse,'createDemoShipment',dict(id=cod_id))
call(warehouse,'orderStep',dict(id=cod_id,status='HANDED',courierId=courier_id))
assert any(o['id']==cod_id for o in courier.get('/api/shop').json()['view']['staff']['deliveries'])
call(warehouse,'demoShippingEvent',dict(id=cod_id,status='SHIPPING',eventId='blocked'),400)
call(courier,'orderStep',dict(id=cod_id,status='SHIPPING'))
call(courier,'orderStep',dict(id=cod_id,status='DELIVERED',collectedAmount=q['total']))
call(courier,'remitCOD',dict(id=cod_id,amount=q['total']))
acc=staff['ACCOUNTANT']
row=next(o for o in acc.get('/api/shop').json()['view']['staff']['orders'] if o['id']==cod_id)['tracking']['statement']
assert call(acc,'codPreview',dict(rows=[row]))['result']['rows'][0]['status']=='MATCH'
call(acc,'codConfirm',dict(rows=[row]))
assert call(acc,'codPreview',dict(rows=[row]))['result']['rows'][0]['status']=='ALREADY'
print('Demo COD: warehouse handover to courier, delivery, statement, accountant preview and confirmation passed')
