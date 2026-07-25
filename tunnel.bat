@echo off
title NCR Tunnel
echo ==========================================
echo   NCR SSH Tunnel (serveo.net)
echo ==========================================
echo.
echo This creates a public URL for external access.
echo Press Ctrl+C to stop the tunnel.
echo.
ssh -o StrictHostKeyChecking=no -o ServerAliveInterval=60 -R 80:localhost:8000 serveo.net
echo.
pause
