# Mendeleev

Tabla periódica de escritorio, hecha con Python y PySide6. Pensada para que sea linda, cómoda y rápida.

- Tabla periódica interactiva con las 118 casillas y colores por categoría.
- Tarjetas de elementos: elegís qué propiedades ver, como en la planilla original.
- Exportador de tablas periódicas en A4 armadas a gusto: elegís qué propiedades van en cada casilla y con qué colores.

## Cómo correrla

```powershell
py -3.13 -m venv .venv
.venv\Scripts\pip install -r requirements-dev.txt
.venv\Scripts\python main.py
```

Los datos salen de la librería [`mendeleev`](https://github.com/lmmentel/mendeleev) y los textos en español de la planilla original. Para regenerarlos se corre `tools/build_dataset.py`.

## Instalarla en Windows

```powershell
.venv\Scripts\python tools\instalar.py
```

Construye `Mendeleev.exe` (PyInstaller, sin consola), lo copia a `%LOCALAPPDATA%\Programs\Mendeleev`
(si había una versión anterior la cierra y la reemplaza) y crea accesos directos en el **Escritorio** y
en el **Menú Inicio**. No pide permisos de administrador. Aparece en «Aplicaciones instaladas».

- En la barra de tareas y en el Administrador de tareas se ve como **Mendeleev**, con su ícono, sin
  mezclarse con `python.exe` ni con otras apps Python. Se puede anclar a la barra.
- Si ya está abierta, abrirla de nuevo trae al frente la ventana existente.
- `--sin-build` instala el `dist/` ya construido; `--sin-escritorio` no crea el acceso del Escritorio.
- `--dev` no compila nada: los accesos abren `main.py` de este clon con el `pythonw` del `.venv`, así
  cada commit o `git pull` se ve al abrir, sin recompilar. Es el modo para la PC donde se desarrolla.

Para quitarla:

```powershell
.venv\Scripts\python tools\desinstalar.py
```

Con `--con-preferencias` borra también las preferencias guardadas (`HKCU\Software\Tiniebla\Mendeleev`).

Otras herramientas: `toolsuild_exe.py` solo construye `dist\Mendeleev\`, y `tools\make_icon.py`
regenera `mendeleev_appssets\mendeleev.ico` desde el logo.

---
San Martín de los Andes, Argentina
