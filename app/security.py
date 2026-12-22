# TÁC DỤNG: Hàm bảo mật dùng chung: digest() (SHA-256), token() (chuỗi ngẫu nhiên),
#   hash_password()/verify_password() (PBKDF2-SHA256, 600.000 vòng).
# NHẬN TỪ: app/main.py (phiên), app/service.py (mật khẩu, mã khôi phục, chữ ký báo giá),
#   app/demo_integrations.py (token).
# GỬI ĐẾN / CHUYỂN TIẾP: Không gọi file nào trong dự án (chỉ thư viện chuẩn).
import hashlib
import hmac
import secrets

def digest(value): return hashlib.sha256(value.encode()).hexdigest()
def token(): return secrets.token_urlsafe(32)
def hash_password(value):
    salt=secrets.token_hex(16)
    return salt+':'+hashlib.pbkdf2_hmac('sha256',value.encode(),salt.encode(),600000).hex()
def verify_password(value,stored):
    if not stored or ':' not in stored:return False
    salt,expected=stored.split(':',1)
    return hmac.compare_digest(hashlib.pbkdf2_hmac('sha256',value.encode(),salt.encode(),600000).hex(),expected)
