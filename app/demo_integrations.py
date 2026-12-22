# TÁC DỤNG: Mô phỏng bên thứ ba khi chạy demo: OTP (requestOtp/verifyOtp), cổng thanh toán online
#   (startOnline/finishDemoPayment), hãng vận chuyển (createDemoShipment/demoShippingEvent).
#   Chỉ bật khi HOCMART_DEMO_GATEWAYS=1, DB tên HocMartFastAPI_Test_*, không có HOCMART_ODBC, request từ localhost.
# NHẬN TỪ: app/service.py (Service.execute chuyển các action demo sang đây).
# GỬI ĐẾN / CHUYỂN TIẾP:
#   -> app/service.py  : OTP đúng thì gọi lại svc.execute('register'|'resetPassword'|'profile');
#                        thanh toán gọi svc.refresh_payment(), svc.history(), svc.cancel();
#                        sự kiện vận chuyển gọi svc.order_action('orderStep')
#   -> app/database.py : DB_NAME, tables
#   -> app/security.py : token()
"""Local demonstration of the external participants in HọcMart sequences."""
import hmac
import os
import secrets
from datetime import timedelta

from sqlalchemy import and_

from .database import DB_NAME, tables as T
from .security import token


def enabled():
    return (os.getenv('HOCMART_DEMO_GATEWAYS') == '1'
            and DB_NAME.startswith('HocMartFastAPI_Test_')
            and not os.getenv('HOCMART_ODBC'))


def otp_hash(key, challenge_id, value):
    return hmac.new(key.encode(), f'{challenge_id}:{value}'.encode(), 'sha256').hexdigest()


def otp(svc, action, data):
    from .service import check, now, number, phone, required, string

    purpose = data.get('purpose')
    check(purpose in ('REGISTER', 'RESET', 'CHANGE_PHONE'), 'Mục đích OTP không hợp lệ.')
    destination = phone(data.get('phone'))
    account_id = svc.user()['id'] if purpose == 'CHANGE_PHONE' else None
    if action == 'requestOtp':
        svc.rate('otp-send', 10)
        if account_id:
            check(destination != svc.u['soDienThoai'], 'Số mới phải khác số hiện tại.')
            check(not svc.rows('TaiKhoan', T['TaiKhoan'].c.soDienThoai == destination),
                  'Số điện thoại đã được sử dụng.')
        previous = svc.rows('MaXacThuc', and_(
            T['MaXacThuc'].c.soDienThoaiDich == destination,
            T['MaXacThuc'].c.mucDich == purpose,
            T['MaXacThuc'].c.trangThai == 'PENDING',
        ))
        value = f'{secrets.randbelow(1000000):06d}'
        # Bind the challenge to the browser session and its target account.
        for challenge in previous:
            if hmac.compare_digest(challenge['otpHash'][:16], svc.ctx['hash'][:16]):
                svc.edit('MaXacThuc', challenge['id'], trangThai='EXPIRED')
        challenge_id = svc.insert('MaXacThuc', taiKhoanId=account_id,
            soDienThoaiDich=destination, mucDich=purpose, otpHash='pending',
            taoLuc=now(), hetHanLuc=now()+timedelta(minutes=5), soLanSai=0,
            trangThai='PENDING')
        svc.edit('MaXacThuc', challenge_id,
                 otpHash=svc.ctx['hash'][:16]+otp_hash(svc.ctx['token'], challenge_id, value)[:48])
        return {'challengeId': challenge_id, 'demoCode': value}

    challenge_id = number(data.get('challengeId'), 1)
    challenge = svc.one('MaXacThuc', challenge_id, False)
    check(challenge and challenge['mucDich'] == purpose
          and challenge['soDienThoaiDich'] == destination
          and challenge['taiKhoanId'] == account_id
          and challenge['otpHash'][:16] == svc.ctx['hash'][:16]
          and challenge['trangThai'] == 'PENDING' and challenge['hetHanLuc'] > now(),
          'Mã đã hết hiệu lực. Hãy gửi mã mới.')
    expected = svc.ctx['hash'][:16]+otp_hash(svc.ctx['token'], challenge_id, string(data.get('otp'), 6))[:48]
    if not hmac.compare_digest(expected, challenge['otpHash']):
        attempts = challenge['soLanSai']+1
        svc.edit('MaXacThuc', challenge_id, soLanSai=attempts,
                 trangThai='LOCKED' if attempts >= 5 else 'PENDING')
        return {'error': 'OTP không đúng hoặc đã bị khóa.', 'status': 400}
    # Keep the existing session, password and cart behavior.
    if purpose == 'REGISTER':
        result = svc.execute('register', data, otp_verified=True)
    elif purpose == 'RESET':
        result = svc.execute('resetPassword', data, otp_verified=True)
    else:
        result = svc.execute('profile', data, otp_verified=True)
    if not result.get('error'):
        svc.edit('MaXacThuc', challenge_id, trangThai='USED')
    return result


def payment(svc, action, data):
    from .service import check, now, number, string

    order = svc.one('DonHang', number(data.get('id'), 1))
    svc.own(order, data)
    check(order['phuongThucThanhToan'] == 'ONLINE', 'Đơn này dùng COD.')
    if action == 'startOnline':
        check(order['trangThaiDon'] == 'WAIT_PAYMENT' and order['hanThanhToan'] > now(),
              'Đơn đã hết hạn hoặc không còn chờ thanh toán.')
        pending = svc.rows('GiaoDichThanhToan', and_(
            T['GiaoDichThanhToan'].c.donId == order['id'],
            T['GiaoDichThanhToan'].c.loai == 'ONLINE',
            T['GiaoDichThanhToan'].c.trangThai == 'PENDING'))
        if pending:
            return {'reference': pending[0]['maThamChieu']}
        ref = 'DEMO-'+token()
        svc.insert('GiaoDichThanhToan', donId=order['id'], loai='ONLINE',
                   maThamChieu=ref, khoaChongLap=token(), soTien=order['tongThanhToan'],
                   trangThai='PENDING', taoLuc=now())
        return {'reference': ref}

    references = svc.rows('GiaoDichThanhToan', T['GiaoDichThanhToan'].c.maThamChieu == string(data.get('reference'), 128))
    check(references and references[0]['donId'] == order['id'] and references[0]['loai']=='ONLINE',
          'Không tìm thấy giao dịch thanh toán.')
    tx = references[0]
    outcome = data.get('outcome')
    check(outcome in ('SUCCESS','FAILED'), 'Kết quả không hợp lệ.')
    if tx['trangThai'] != 'PENDING':
        return {'status': tx['trangThai']}
    check(tx['soTien'] == order['tongThanhToan'], 'Số tiền giao dịch không khớp.')
    if order['trangThaiDon'] != 'WAIT_PAYMENT' or order['hanThanhToan'] <= now():
        if order['trangThaiDon'] == 'WAIT_PAYMENT':
            svc.cancel(order, 'Hết hạn thanh toán')
        svc.edit('GiaoDichThanhToan', tx['id'], trangThai='FAILED', hoanTatLuc=now())
        return {'status':'EXPIRED'}
    svc.edit('GiaoDichThanhToan', tx['id'], trangThai=outcome, hoanTatLuc=now())
    if outcome == 'SUCCESS':
        svc.refresh_payment(order['id'])
        svc.history(order, 'PENDING', 'Cổng mô phỏng xác nhận đã thanh toán')
    return {'status':outcome}


def shipping(svc, action, data):
    from .service import check, code, now, number, required

    order = svc.one('DonHang', number(data.get('id'), 1))
    svc.role('WAREHOUSE')
    shipments = svc.rows('VanDon', T['VanDon'].c.donId == order['id'])
    if action == 'createDemoShipment':
        check(order['trangThaiDon'] == 'PACKED', 'Chỉ tạo vận đơn cho đơn đã đóng gói.')
        cancel = svc.rows('YeuCauHuy', and_(T['YeuCauHuy'].c.donId == order['id'],
                    T['YeuCauHuy'].c.trangThai.in_(['REQUESTED','WAIT_WAREHOUSE'])))
        check(not cancel, 'Đơn đang có yêu cầu hủy.')
        if shipments:
            return {'trackingCode':shipments[0]['trackingNumber']}
        carrier = svc.rows('DonViVanChuyen', T['DonViVanChuyen'].c.ma == 'DEMO')
        carrier_id = carrier[0]['id'] if carrier else svc.insert(
            'DonViVanChuyen', ma='DEMO', ten='Hãng vận chuyển mô phỏng', trangThai='ACTIVE')
        ref = code('DEMO-')
        svc.insert('VanDon', donId=order['id'], donViVanChuyenId=carrier_id, trackingNumber=ref,
            trangThai='WAIT_PICKUP', tienCOD=order['tongThanhToan'] if order['phuongThucThanhToan']=='COD' else 0,
            phiGiaoHang=order['phiGiao'], taoLuc=now())
        return {'trackingCode':ref}
    check(shipments and svc.one('DonViVanChuyen',shipments[0]['donViVanChuyenId'])['ma']=='DEMO',
          'Đơn chưa có vận đơn mô phỏng.')
    shipment = shipments[0]
    check(not shipment['nguoiGiaoId'], 'Đơn đã phân công cho người giao nội bộ.')
    event_id = required(data.get('eventId'),'mã sự kiện',128)
    if svc.rows('LichSuVanChuyen', and_(T['LichSuVanChuyen'].c.vanDonId==shipment['id'],
                                       T['LichSuVanChuyen'].c.maSuKien==event_id)):
        return {'duplicate':True}
    status=data.get('status')
    check(status in ('SHIPPING','DELIVERED','EXCEPTION','RETURNING'), 'Trạng thái giao hàng không hợp lệ.')
    return svc.order_action('orderStep', {**data, 'eventId':event_id, '_demo':True, 'note':'Cập nhật từ hãng mô phỏng'})
