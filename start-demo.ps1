# TÁC DỤNG: Chạy bản demo (cổng 8018): đặt biến môi trường SQL Server, DB HocMartFastAPI_Test_Demo,
#   bật HOCMART_DEMO_GATEWAYS=1, khởi tạo DB rồi chạy server.
# GỬI ĐẾN / CHUYỂN TIẾP:
#   -> scripts/init_db.py : tạo/cập nhật database demo
#   -> uvicorn app.main:app (app/main.py), chế độ demo dùng app/demo_integrations.py
param(
    [string]$Server = 'localhost\SQLEXPRESS',
    [string]$Driver = 'ODBC Driver 17 for SQL Server',
    [string]$Python = 'python'
)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
Remove-Item Env:HOCMART_ODBC -ErrorAction SilentlyContinue
$env:HOCMART_SERVER = $Server
$env:HOCMART_DRIVER = $Driver
$env:HOCMART_DATABASE = 'HocMartFastAPI_Test_Demo'
$env:HOCMART_DEMO_GATEWAYS = '1'
& $Python -X utf8 -B scripts/init_db.py
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $Python -X utf8 -B -m uvicorn app.main:app --host 127.0.0.1 --port 8018
exit $LASTEXITCODE
