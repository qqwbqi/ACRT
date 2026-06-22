# Fix File Permissions
param(
    [string]$TargetPath = ""
)

if (-not $TargetPath) {
    Write-Host "Usage: .\fix_permissions.ps1 -TargetPath <path>" -ForegroundColor Yellow
    exit 1
}

if (-not (Test-Path $TargetPath)) {
    Write-Host "Path not found: $TargetPath" -ForegroundColor Red
    exit 1
}

Write-Host "Taking ownership of: $TargetPath" -ForegroundColor Yellow
takeown /f $TargetPath /r /d y 2>$null

Write-Host "Granting full control to Administrators..." -ForegroundColor Yellow
icacls $TargetPath /grant Administrators:F /T /Q 2>$null

Write-Host "Granting full control to SYSTEM..." -ForegroundColor Yellow
icacls $TargetPath /grant SYSTEM:F /T /Q 2>$null

Write-Host "Permission fix complete for: $TargetPath" -ForegroundColor Green
