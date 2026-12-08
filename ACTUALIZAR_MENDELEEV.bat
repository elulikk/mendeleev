@echo off
rem Salida de emergencia: actualiza Mendeleev desde GitHub aunque la app no llegue a abrir.
rem Solo avanza (fast-forward): si hay cambios sin guardar o commits propios, no toca nada.
chcp 65001 >nul
cd /d "%~dp0"
echo Actualizando Mendeleev desde GitHub...
git pull --ff-only origin main
if errorlevel 1 (
  echo.
  echo No se pudo actualizar: revisa si hay cambios sin guardar ^(git status^) o si falta internet.
  pause
  exit /b 1
)
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements.txt
)
echo.
echo Listo. Abri Mendeleev de nuevo.
pause
