# TÁC DỤNG: Điểm vào HTTP của backend FastAPI. Kiểm tra request (Origin, JSON, kích thước),
#   đọc cookie phiên hm_session, mở transaction SQL Server + khóa sp_getapplock, bắt lỗi và trả JSON.
#   Endpoint: POST/GET /api/shop (mọi nghiệp vụ), POST/GET /api/files (ảnh), GET /api/health, / (trang SPA).
# NHẬN TỪ: static/app.js (app.call -> /api/shop, upload -> /api/files), tests/*, scripts/create_demo_accounts.py.
# GỬI ĐẾN / CHUYỂN TIẾP:
#   -> app/service.py   : Service.expire_online_orders(), Service.execute(action), Service.view()
#   -> app/database.py  : engine, ROOT, tables (kết nối và bảng)
#   -> app/security.py  : digest(), token() cho phiên
#   -> static/index.html: trả về trang chủ; /static phục vụ thư mục static/
import json
import logging
import os
import re
import secrets
from pathlib import Path
from contextlib import contextmanager
from fastapi import FastAPI,Request
from fastapi.responses import JSONResponse,FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError,SQLAlchemyError
from .database import engine,ROOT,tables as T
from .service import Service,Fault,now
from .security import digest,token

app=FastAPI(title='LearnSmart FastAPI',version='1.0.0')
UPLOADS=ROOT/'uploads';UPLOADS.mkdir(exist_ok=True)
logger=logging.getLogger('hocmart')

def context(request):
    value=request.cookies.get('hm_session','')
    if not re.fullmatch(r'[A-Za-z0-9_-]{43}',value):value=token()
    return dict(token=value,hash=digest(value),ip=digest(request.client.host if request.client else 'local'),local=request.client and request.client.host in ('127.0.0.1','::1','testclient'))

@contextmanager
def transaction(ctx):
    with engine.begin() as c:
        # One database-owned lock serializes related mutations across all workers.
        # Stock/order/coupon/payment changes commit or roll back together.
        c.execute(text("SET XACT_ABORT ON"))
        result=c.execute(text("DECLARE @r int; EXEC @r=sp_getapplock @Resource='HocMart.Business', @LockMode='Exclusive', @LockOwner='Transaction', @LockTimeout=10000; SELECT @r")).scalar()
        if result<0:raise Fault('Hệ thống đang bận. Vui lòng thử lại.',409)
        yield Service(c,ctx)

def valid_origin(request):
    origin=request.headers.get('origin','')
    return origin==str(request.base_url).rstrip('/')

@app.api_route('/api/shop',methods=['GET','POST'])
async def shop(request:Request):
    ctx=context(request)
    headers={'Cache-Control':'no-store'}
    try:
        action=None;data={}
        if request.method=='POST':
            if not valid_origin(request):raise Fault('Nguồn yêu cầu không hợp lệ.',403)
            if not request.headers.get('content-type','').startswith('application/json'):raise Fault('Yêu cầu JSON.',415)
            body=await request.body()
            if len(body)>200000:raise Fault('Yêu cầu quá lớn.',413)
            try:payload=json.loads(body)
            except (ValueError,UnicodeError):raise Fault('JSON không hợp lệ.')
            if not isinstance(payload,dict) or not isinstance(payload.get('action'),str) or not isinstance(payload.get('data',{}),dict):raise Fault('Dữ liệu yêu cầu không hợp lệ.')
            action=payload['action'];data=payload.get('data',{})
        with transaction(ctx) as svc:
            svc.expire_online_orders()
            result=svc.execute(action,data) if action else {}
            output={'result':result,'view':svc.view()}
        response=JSONResponse(output,status_code=result.get('status',200) if result.get('error') else 200,headers=headers)
    except Fault as e:response=JSONResponse({'error':e.message},status_code=e.status,headers=headers)
    except IntegrityError:
        response=JSONResponse({'error':'Dữ liệu trùng hoặc vi phạm ràng buộc. Kiểm tra số điện thoại, SKU, mã và số lượng.'},status_code=409,headers=headers)
    except SQLAlchemyError:
        logger.exception('SQL Server operation failed')
        response=JSONResponse({'error':'Không thể truy cập SQL Server. Kiểm tra cấu hình kết nối và khởi tạo database.'},status_code=503,headers=headers)
    response.set_cookie('hm_session',ctx['token'],httponly=True,samesite='strict',secure=request.url.scheme=='https',max_age=7*86400)
    return response

@app.post('/api/files')
async def upload(request:Request):
    try:
        if not valid_origin(request):raise Fault('Nguồn yêu cầu không hợp lệ.',403)
        if not request.cookies.get('hm_session'):raise Fault('Vui lòng tải lại trang.',401)
        mime=request.headers.get('content-type');ext={'image/png':'png','image/jpeg':'jpg','image/webp':'webp'}.get(mime)
        if not ext:raise Fault('Chỉ nhận ảnh PNG/JPG/WEBP.')
        chunks=[];length=0
        async for chunk in request.stream():
            length+=len(chunk)
            if length>3*1024*1024:raise Fault('Ảnh tối đa 3 MB.',413)
            chunks.append(chunk)
        body=b''.join(chunks)
        valid=body.startswith(b'\x89PNG\r\n\x1a\n') if ext=='png' else body.startswith(b'\xff\xd8\xff') if ext=='jpg' else body.startswith(b'RIFF') and body[8:12]==b'WEBP'
        if not valid or len(body)<12:raise Fault('Nội dung ảnh không hợp lệ.')
        key=secrets.token_hex(16)+'.'+ext;ctx=context(request)
        with transaction(ctx) as svc:
            svc.authenticate();svc.rate('upload',30);svc.insert('TepTaiLen',id=key,chuPhien=ctx['hash'],taiKhoanId=svc.u['id'] if svc.u else None,loaiTep=mime,dungLuong=length,taoLuc=now())
            (UPLOADS/key).write_bytes(body)
        return {'url':'/api/files/'+key}
    except Fault as e:return JSONResponse({'error':e.message},status_code=e.status)

@app.get('/api/files/{key}')
def file(key:str,request:Request):
    if not re.fullmatch(r'[a-f0-9]{32}\.(png|jpg|webp)',key):return JSONResponse({'error':'Không tìm thấy tệp.'},404)
    ctx=context(request);url='/api/files/'+key
    with transaction(ctx) as svc:
        svc.authenticate();f=svc.one('TepTaiLen',key,False)
        if not f or not (UPLOADS/key).is_file():return JSONResponse({'error':'Không tìm thấy tệp.'},404)
        public=any(p['url']==url and svc.one('SanPham',p['sanPhamId'])['trangThai']=='ACTIVE' for p in svc.rows('AnhSanPham')) or any(c['anhDaiDien']==url and c['trangThai']=='ACTIVE' for c in svc.rows('DanhMuc')) or any(a['url']==url and svc.one('DanhGia',a['danhGiaId'])['trangThai']=='PUBLISHED' for a in svc.rows('TepDanhGia'))
        allowed=public or f['chuPhien']==ctx['hash'] or svc.u and (f['taiKhoanId']==svc.u['id'] or set(svc.u['roles']).intersection({'ADMIN','SALES','WAREHOUSE','ACCOUNTANT'}))
        if not allowed:return JSONResponse({'error':'Không có quyền đọc tệp.'},403)
        return FileResponse(UPLOADS/key,media_type=f['loaiTep'],headers={'X-Content-Type-Options':'nosniff','Cache-Control':'public,max-age=3600' if public else 'private,no-store'})

@app.get('/api/health')
def health():
    try:
        with engine.connect() as c:c.execute(text('SELECT 1'))
        return {'status':'ok','backend':'FastAPI','database':'SQL Server','frontend':'HTML/CSS/JavaScript'}
    except SQLAlchemyError:return JSONResponse({'status':'database_unavailable'},503)

@app.middleware('http')
async def headers(request,call_next):
    response=await call_next(request)
    response.headers['X-Content-Type-Options']='nosniff'
    response.headers['Referrer-Policy']='same-origin'
    response.headers['X-Frame-Options']='DENY'
    return response

app.mount('/static',StaticFiles(directory=ROOT/'static'),name='static')
@app.get('/')
def home():return FileResponse(ROOT/'static/index.html')
