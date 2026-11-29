@echo off
setlocal
title Status Diario SGM-FM
color 0B
cd /d "%~dp0"

set "MPFM_PORT=8765"
set "MPFM_HOST=127.0.0.1"
set "MPFM_URL=http://%MPFM_HOST%:%MPFM_PORT%"
set "PAGE_URL=%MPFM_URL%/engenheiro-medicao"
set "PID_FILE=%CD%\.tmp_server_pid.txt"
set "LOG_OUT=%CD%\.tmp_server_out.log"
set "LOG_ERR=%CD%\.tmp_server_err.log"

echo.
echo  =========================================
echo    STATUS DIARIO SGM-FM (Engenheiro de Medicao)
echo  =========================================
echo.

rem Se o servidor ja estiver rodando (aberto por este ou outro atalho),
rem so abre a pagina do status diario direto, sem reiniciar nada.
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "try { $r = Invoke-WebRequest -UseBasicParsing '%MPFM_URL%/api/health' -TimeoutSec 2; if ($r.StatusCode -eq 200) { exit 0 } else { exit 1 } } catch { exit 1 }"
if not errorlevel 1 (
    echo  Servidor ja esta rodando. Abrindo tela...
    start "" "%PAGE_URL%"
    goto :fim
)

python --version >nul 2>&1
if errorlevel 1 (
    echo  [ERRO] Python nao encontrado.
    echo  Instale em: https://www.python.org/downloads/
    pause
    exit /b 1
)

echo  Verificando dependencias...
python -c "import fastapi, uvicorn, multipart, pypdf, pdfplumber, pandas, openpyxl, xlsxwriter, numpy, dotenv" >nul 2>&1
if errorlevel 1 (
    echo  Instalando dependencias locais necessarias...
    python -m pip install -r requirements-core.txt --quiet --disable-pip-version-check
    if errorlevel 1 (
        echo  [ERRO] Dependencias ausentes e instalacao indisponivel.
        pause
        exit /b 1
    )
)

if exist "%PID_FILE%" del /f /q "%PID_FILE%" >nul 2>&1
if exist "%LOG_OUT%" del /f /q "%LOG_OUT%" >nul 2>&1
if exist "%LOG_ERR%" del /f /q "%LOG_ERR%" >nul 2>&1

echo  Iniciando servidor em segundo plano...
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$env:MPFM_PORT='%MPFM_PORT%';" ^
  "$env:MPFM_HOST='%MPFM_HOST%';" ^
  "$env:MPFM_AUTH_ENABLED='false';" ^
  "$env:MPFM_PUBLIC_BASE_URL='%MPFM_URL%';" ^
  "$p = Start-Process python -ArgumentList 'server.py' -WorkingDirectory '%CD%' -PassThru -WindowStyle Hidden -RedirectStandardOutput '%LOG_OUT%' -RedirectStandardError '%LOG_ERR%';" ^
  "Set-Content -Path '%PID_FILE%' -Value $p.Id"

if errorlevel 1 (
    echo  [ERRO] Falha ao iniciar o servidor em segundo plano.
    pause
    exit /b 1
)

set "SERVER_READY="
for /L %%I in (1,1,20) do (
    powershell -NoProfile -ExecutionPolicy Bypass -Command ^
      "try { $r = Invoke-WebRequest -UseBasicParsing '%MPFM_URL%/api/health' -TimeoutSec 2; if ($r.StatusCode -eq 200) { exit 0 } else { exit 1 } } catch { exit 1 }"
    if not errorlevel 1 (
        set "SERVER_READY=1"
        goto :server_ready
    )
    timeout /t 1 >nul
)

:server_ready
if not defined SERVER_READY (
    echo  [ERRO] O servidor nao respondeu ao health check.
    if exist "%LOG_ERR%" (
        echo.
        echo  Ultimas linhas do erro:
        powershell -NoProfile -ExecutionPolicy Bypass -Command "Get-Content '%LOG_ERR%' -Tail 20"
    )
    pause
    exit /b 1
)

start "" "%PAGE_URL%"

:fim
echo  Pronto. Tela do Status Diario aberta em:
echo    %PAGE_URL%
echo  Para parar o servidor depois:
echo    taskkill /PID ^<PID do arquivo .tmp_server_pid.txt^> /F
echo.
endlocal
exit /b 0
