@echo off
title Dashboard Mantenimiento
cd /d "%~dp0"
set _MSAAS_STREAMLIT=1

echo.
echo  ==========================================
echo   Panel de Mantenimiento - Iniciando...
echo  ==========================================
echo.

python -m streamlit run app.py --server.port 8501

pause
