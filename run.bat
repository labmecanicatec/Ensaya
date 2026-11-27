@echo off
REM Cambiar al directorio del script
cd /d "%~dp0"

REM Ejecutar la aplicación Streamlit
python launcher.py

REM Hacer una pausa si ocurre un error
if errorlevel 1 (
    echo.
    echo Error al ejecutar la aplicacion.
    echo Asegurate de tener Python instalado y las dependencias.
    pause
)
