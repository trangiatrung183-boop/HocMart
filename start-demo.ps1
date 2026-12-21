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
