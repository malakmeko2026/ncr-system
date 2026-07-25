$startupFolder = [Environment]::GetFolderPath('Startup')
$shortcutPath = Join-Path $startupFolder "NCR_Server.lnk"
$batPath = "C:\Users\malak\OneDrive - AL DOUSARI GROUP General Trading and Contracting Co\Desktop\N C R\start_ncr.bat"

$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($shortcutPath)
$shortcut.TargetPath = $batPath
$shortcut.WorkingDirectory = "C:\Users\malak\OneDrive - AL DOUSARI GROUP General Trading and Contracting Co\Desktop\N C R"
$shortcut.WindowStyle = 7
$shortcut.Description = "Start NCR Django Server"
$shortcut.Save()

Write-Host "Startup shortcut created: $shortcutPath"
Write-Host ""
Write-Host "The NCR server will now start automatically when you log in."
Write-Host "To test, run: start_ncr.bat"
Write-Host ""
Write-Host "For external access through firewall, install ngrok from https://ngrok.com/download"
Write-Host "Then run: ngrok http 8000"
