$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Start-Process powershell -ArgumentList '-NoExit','-Command',"Set-Location '$root'; .\start-backend.bat"
Start-Sleep -Seconds 2
Start-Process powershell -ArgumentList '-NoExit','-Command',"Set-Location '$root'; .\start-frontend.bat"
Write-Host 'VentureMind AI is starting. Open http://localhost:5173 after npm setup completes.' -ForegroundColor Green
