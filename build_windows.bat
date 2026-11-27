@echo off
setlocal

set "PROJECT_DIR=%~dp0"

cd /d "%PROJECT_DIR%"

if not exist "%PROJECT_DIR%app.py" (
  echo No se encontro app.py en "%PROJECT_DIR%"
  exit /b 1
)

if not exist "%PROJECT_DIR%ensaya\" (
  echo No se encontro la carpeta ensaya en "%PROJECT_DIR%"
  exit /b 1
)

python -m pip install --upgrade pip
python -m pip install -r requirements.txt pyinstaller

pyinstaller ^
  --noconfirm ^
  --clean ^
  --name Ensaya ^
  --windowed ^
  --add-data "%PROJECT_DIR%app.py;." ^
  --add-data "%PROJECT_DIR%ensaya;ensaya" ^
  --add-data "%PROJECT_DIR%assets;assets" ^
  --add-data "%PROJECT_DIR%.streamlit;.streamlit" ^
  --collect-all streamlit ^
  --collect-all altair ^
  --collect-all pandas ^
  --collect-all numpy ^
  --collect-all pyarrow ^
  "%PROJECT_DIR%launcher.py"

echo.
echo Ejecutable generado en dist\Ensaya\Ensaya.exe
pause
