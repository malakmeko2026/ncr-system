# NCR - Mobile & Desktop Setup Script
# Run this after installing Node.js (https://nodejs.org)

Write-Host "=== NCR - Mobile & Desktop Setup ===" -ForegroundColor Cyan

# 1. Capacitor (Android)
Write-Host "`n[1/3] Setting up Capacitor for Android..." -ForegroundColor Yellow
npm init -y
npm install @capacitor/core @capacitor/cli @capacitor/android
npx cap init NCRManagement com.ncr.management --webDir static
npx cap add android
Write-Host "Done! Open Android Studio:" -ForegroundColor Green
Write-Host "  npx cap open android" -ForegroundColor Gray

# 2. Tauri (Desktop - requires Rust: https://rustup.rs)
Write-Host "`n[2/3] Tauri (Desktop) - Requires Rust installed" -ForegroundColor Yellow
Write-Host "  npm install -g @tauri-apps/cli" -ForegroundColor Gray
Write-Host "  npx tauri dev    # Run in dev mode" -ForegroundColor Gray
Write-Host "  npx tauri build  # Build installer" -ForegroundColor Gray

# 3. PWA (already configured)
Write-Host "`n[3/3] PWA already configured!" -ForegroundColor Green
Write-Host "  Open the app in Chrome/Edge and install from the address bar." -ForegroundColor Gray

Write-Host "`n=== Setup Complete ===" -ForegroundColor Cyan
Write-Host "For detailed instructions see: MOBILE_DESKTOP.md" -ForegroundColor Gray
