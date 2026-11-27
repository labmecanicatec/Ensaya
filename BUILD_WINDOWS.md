# Empaquetado para Windows

Para llevar la aplicacion a otro PC y abrirla con doble click, el enfoque recomendado es generar un ejecutable con `PyInstaller`.

## Importante

- El `.exe` debe construirse en Windows si el PC destino es Windows.
- `PyInstaller` no genera ejecutables de Windows de forma fiable desde Linux.
- Ejecuta `build_windows.bat` desde una terminal normal, no como administrador.
- El PC destino no necesita Python si usas el ejecutable generado.

El script usa rutas absolutas basadas en la carpeta del propio `.bat`, asi que debe encontrar `app.py`, `launcher.py` y las carpetas `ensaya`, `assets` (escudo de la universidad) y `.streamlit` (colores institucionales) aunque abras el proyecto desde otra unidad o desde un acceso directo.

## Como generar el ejecutable

1. Copia esta carpeta del proyecto a un PC con Windows.
2. Abre `build_windows.bat` con doble click o desde `cmd`.
3. Espera a que termine el proceso de empaquetado.
4. Toma la carpeta `dist\Ensaya` completa.

## Avisos habituales

- `DEPRECATION: Running PyInstaller as admin is not necessary nor sensible`: no bloquea el build ahora, pero conviene ejecutar el script sin privilegios de administrador.
- `Failed to collect submodules for 'streamlit.external.langchain'`: es un aviso comun si `langchain` no esta instalado; no afecta a esta app si no usas esa integracion.
- `Failed to collect submodules for 'pandas.plotting._matplotlib'`: indica que `matplotlib` no esta instalado; no afecta mientras la aplicacion no use graficos de pandas basados en matplotlib.

Si aparece `Unable to find ... when adding binary and data files`, normalmente significa que falta `app.py` o la carpeta `ensaya` en la copia del proyecto desde la que estas ejecutando `build_windows.bat`.

## Que se entrega al otro PC

Entrega la carpeta completa:

- `dist\Ensaya\Ensaya.exe`
- todos los archivos que PyInstaller deje junto al ejecutable

No entregues solo el `.exe` si PyInstaller genera una carpeta con dependencias.

## Uso en el PC destino

1. Abre `Ensaya.exe` con doble click.
2. La aplicacion levantara un servidor local.
3. Se abrira el navegador automaticamente en una URL local, normalmente `http://127.0.0.1:8501`.
4. Si `8501` esta ocupado, el lanzador probara `8502`, `8503` y asi sucesivamente.

## Si quieres un unico archivo

Puedes probar `--onefile`, pero con Streamlit suele arrancar mas lento y puede ser menos estable. Para una app interna, `--windowed` con carpeta `dist\Ensaya` suele ser la opcion mas robusta.
