# TÁC DỤNG: Chạy server FastAPI thường (cổng 8000) với cấu hình DB lấy từ biến môi trường HOCMART_*.
# GỬI ĐẾN / CHUYỂN TIẾP:
#   -> uvicorn app.main:app (app/main.py) -> phục vụ static/ và /api/*
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$env:PYTHONUTF8 = '1'
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
