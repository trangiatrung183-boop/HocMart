# TÁC DỤNG: Tạo tài khoản demo cho từng vai trò (ADMIN, SALES, WAREHOUSE, ACCOUNTANT, COURIER)
#   trên server đang chạy; lưu thông tin đăng nhập vào LOCAL_ACCOUNTS.md và .runtime/demo_accounts.json.
# NHẬN TỪ: chạy tay sau khi server đã chạy (start.ps1 / start-demo.ps1).
# GỬI ĐẾN / CHUYỂN TIẾP:
#   -> HTTP POST /api/shop (app/main.py -> app/service.py): bootstrap, saveAccount, login...
#   -> app/database.py : ROOT (đường dẫn thư mục dự án)
"""Provision local demo logins; keep credentials in the ignored local files."""
import argparse
import json
import secrets
import sys
from pathlib import Path

import httpx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.database import ROOT

DEMO_ROLES = {
    'ADMIN': ('0900000001', 'Quản trị thử nghiệm'),
    'SALES': ('0900000002', 'Bán hàng thử nghiệm'),
    'WAREHOUSE': ('0900000003', 'Kho thử nghiệm'),
    'ACCOUNTANT': ('0900000004', 'Kế toán thử nghiệm'),
    'COURIER': ('0900000005', 'Người giao hàng thử nghiệm'),
}

def main():
    args = argparse.ArgumentParser()
    args.add_argument('--add-courier', action='store_true', help='Add the courier to an existing local demo.')
    args.add_argument('--base-url', choices=['http://127.0.0.1:8000','http://127.0.0.1:8018'], default='http://127.0.0.1:8000')
    args = args.parse_args()
    upgrade = args.add_courier
    target = ROOT / 'LOCAL_ACCOUNTS.md'
    manifest = ROOT / '.runtime' / 'demo_accounts.json'
    base = args.base_url
    with httpx.Client(base_url=base, headers={'Origin': base}, timeout=30, trust_env=False) as client:
        def call(action, data):
            response = client.post('/api/shop', json={'action':action,'data':data})
            response.raise_for_status()
            return response.json()

        if upgrade:
            if not manifest.is_file() or not target.is_file():
                raise SystemExit('Missing local demo credentials. Create the courier in Tài khoản & quyền.')
            accounts = json.loads(manifest.read_text(encoding='utf-8'))
            if 'COURIER' in accounts:
                print('Courier already provisioned. See LOCAL_ACCOUNTS.md.')
                return
            admin = accounts['ADMIN']
            view = call('login', {'phone':admin['phone'], 'password':admin['password']})['view']
            if 'COURIER' not in view['roles']:
                raise SystemExit('Restart the updated FastAPI server before adding the courier.')
            used_phones = {a['phone'] for a in view['staff']['accounts']}
            roles = ['COURIER']
        else:
            if target.exists() or manifest.exists() or not client.get('/api/shop').json()['view']['needsSetup']:
                raise SystemExit('Existing store. To extend an existing demo, pass --add-courier.')
            accounts = {}
            used_phones = set()
            roles = list(DEMO_ROLES)
            manifest.parent.mkdir(exist_ok=True)
            target.write_text('# Tài khoản thử nghiệm FastAPI + SQL Server\n\nChỉ dùng tại http://127.0.0.1:8000/.\n', encoding='utf-8')
        for role in roles:
            phone, name = DEMO_ROLES[role]
            if role == 'COURIER' and phone in used_phones:
                phone = next((f'090000{i:04d}' for i in range(6,10000) if f'090000{i:04d}' not in used_phones),None)
                if phone is None:
                    raise SystemExit('No available demo phone. Create a courier with another number in Tài khoản & quyền.')
            account = dict(name=name,phone=phone,password='HM-'+secrets.token_urlsafe(18),roles=[role])
            result = call('bootstrap' if role=='ADMIN' else 'saveAccount', account)['result']
            account['recovery'] = result['recovery']
            accounts[role] = account
            manifest.write_text(json.dumps(accounts,ensure_ascii=False,indent=2),encoding='utf-8')
            with target.open('a',encoding='utf-8') as output:
                output.write(f"\n- **{role}** — {phone}\n  Mật khẩu: `{account['password']}`\n  Mã khôi phục: `{account['recovery']}`\n")
    print('Demo credentials saved in LOCAL_ACCOUNTS.md.')

if __name__=='__main__':
    main()
