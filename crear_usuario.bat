@echo off
chcp 65001 >nul
title Crear Usuario — Dashboard Riego
cd /d "%~dp0"
echo.
echo ============================================
echo   Gestión de Usuarios — Dashboard Riego
echo ============================================
echo.
python add_user.py
echo.
pause
