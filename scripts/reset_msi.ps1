# Reset MSI Installer
Write-Host "Stopping MSI Server..." -ForegroundColor Yellow
Stop-Service -Name msiserver -Force -ErrorAction SilentlyContinue

Write-Host "Unregistering MSI..." -ForegroundColor Yellow
Start-Process -FilePath "msiexec" -ArgumentList "/unregister" -Wait -NoNewWindow

Write-Host "Re-registering MSI..." -ForegroundColor Yellow
Start-Process -FilePath "msiexec" -ArgumentList "/regserver" -Wait -NoNewWindow

Start-Sleep -Seconds 2

Write-Host "Starting MSI Server..." -ForegroundColor Yellow
Start-Service -Name msiserver -ErrorAction SilentlyContinue

Write-Host "MSI Reset Complete!" -ForegroundColor Green
