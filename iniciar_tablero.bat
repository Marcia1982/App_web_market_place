@echo off
setlocal
cd /d "%~dp0"

set "URL=http://localhost:5000"
set "SALUD=%URL%/salud"

rem Si el tablero ya esta corriendo, no se inicia otra copia: solo se abre el navegador.
curl.exe -s -o NUL --max-time 3 "%SALUD%"
if not errorlevel 1 goto abrir

echo Iniciando el tablero Olist...
start "Tablero Olist" cmd /k uv run python tablero\iniciar_local.py

echo Esperando a que el servidor responda en %URL% ...
set /a intentos=0
:bucle
curl.exe -s -o NUL --max-time 3 "%SALUD%"
if not errorlevel 1 goto abrir
set /a intentos+=1
if %intentos% geq 60 (
  echo El servidor no respondio a tiempo. Revise la ventana "Tablero Olist".
  pause
  exit /b 1
)
ping -n 2 127.0.0.1 >NUL
goto bucle

:abrir
echo Servidor listo. Abriendo %URL%
start "" "%URL%"
endlocal
