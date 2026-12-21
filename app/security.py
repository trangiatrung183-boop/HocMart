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
