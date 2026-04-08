@echo off
REM Arranque principal: API (FastAPI) + React (Vite). Accesible en la red local.
REM API: 0.0.0.0:8000 | Vite: 0.0.0.0:5173 (proxy /api al backend).
REM En otras PCs: http://IPv4_DE_ESTA_PC:5173 (ipconfig en el servidor).

cd /d "%~dp0.."
set "ROOT=%CD%"
set "PYTHONPATH=%ROOT%\src"

if exist "%ROOT%\.venv\Scripts\python.exe" (
  set "PY=%ROOT%\.venv\Scripts\python.exe"
) else (
  set "PY=python"
)

echo.
echo [MSAAS] Iniciando API ^(0.0.0.0:8000^)...
start "MSAAS-API" cmd /k "cd /d "%ROOT%" && set PYTHONPATH=%ROOT%\src && "%PY%" -m uvicorn mantenimiento_saas.api.main:app --host 0.0.0.0 --port 8000"

timeout /t 2 /nobreak >nul

echo [MSAAS] Iniciando Vite ^(0.0.0.0:5173, proxy /api^)...
start "MSAAS-React" cmd /k "cd /d "%ROOT%\web" && npm run dev"

echo.
echo Listo. En ESTA PC: http://localhost:5173
echo En OTRAS PCs ^(misma red^): http://IPv4_DE_ESTA_PC:5173
echo Obtenga IPv4 con: ipconfig
echo.
pause
