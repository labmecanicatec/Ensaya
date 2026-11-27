@echo off
setlocal enabledelayedexpansion

set "PROJECT_DIR=%~dp0"
cd /d "%PROJECT_DIR%"

echo ===================================
echo  Iniciando Ensaya
echo ===================================
echo.

REM Verificar si Python está disponible
python --version >nul 2>&1
if errorlevel 1 (
    echo Error: Python no está instalado o no está en el PATH.
    echo Descargalo desde https://www.python.org/
    pause
    exit /b 1
)

echo Verificando dependencias...
python -m pip install --quiet --upgrade pip >nul 2>&1

REM Instalar dependencias si no existen
python -c "import streamlit, pandas, altair" >nul 2>&1
if errorlevel 1 (
    echo Instalando dependencias necesarias...
    python -m pip install -r requirements.txt
    if errorlevel 1 (
        echo Error al instalar dependencias.
        pause
        exit /b 1
    )
)

echo.
echo Iniciando la aplicacion...
echo Se abrira en tu navegador en http://127.0.0.1:8501
echo.

python launcher.py

if errorlevel 1 (
    echo.
    echo Error al ejecutar la aplicacion.
    pause
)
