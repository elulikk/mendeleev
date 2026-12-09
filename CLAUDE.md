# Mendeleev — reglas del proyecto

App de escritorio de tabla periódica en **Python 3.13 + PySide6**. Reemplaza y mejora la planilla
`F:\OneDrive\Excel\Elementulik.xlsx` (hoja *Selector*: elegís un elemento y las propiedades a ver, y se
muestran en una tarjeta). Prioridades, en orden: **belleza de la interfaz, quality of life, optimización**.
A futuro: vistas 3D (átomo, estructura cristalina), así que no cerrar puertas a `QtQuick3D`/`QOpenGLWidget`.

## Entorno
- Venv en `.venv/` (`py -3.13 -m venv .venv`, `pip install -r requirements-dev.txt`).
- Correr: `.venv/Scripts/python main.py`.
- Regenerar datos: `.venv/Scripts/python tools/build_dataset.py`.
- Regenerar los datos de decaimiento: `.venv/Scripts/python tools/build_decay.py` (→ `data/decay.json`).
- Pruebas: `.venv/Scripts/python -m pytest tests`.
- Regenerar el catálogo del laboratorio: `.venv/Scripts/python tools/build_reactions.py` (valida el balanceo).
- Las subsesiones en worktree crean su propio venv o usan `D:\PROYECTOS\Mendeleev\.venv\Scripts\python.exe`
  con `PYTHONPATH` apuntando a su worktree.

## Estructura
```
main.py                     entrada
mendeleev_app/
  core/schema.py            CONTRATO de datos: propiedades, grupos, categorías (fuente única de verdad)
  core/repository.py        carga lazy del JSON, búsqueda, rangos, format_value() (formato es-AR)
  core/chem.py, core/lab.py fórmulas/ecuaciones y motor del laboratorio (Python puro)
  data/elements.json        dataset generado (no editar a mano: se regenera)
  data/reactions.json       catálogo del laboratorio (generado por tools/build_reactions.py)
  ui/                       ventana, tabla, tarjetas, temas (QSS); ui/lab/ = laboratorio
  export/                   exportador de tabla periódica a PDF/PNG (A4 a gusto)
tools/build_dataset.py      genera elements.json desde la librería `mendeleev` + textos del Excel
capturas/                   capturas para la landing / changelog
```

## Reglas
- Todo el texto de la UI en **español rioplatense** (vos, "elegí", "exportá").
- Números con formato argentino (miles `.`, decimales `,`): usar siempre `repository.format_value()`.
- Nunca leer el Excel en tiempo de ejecución: la app solo lee `data/elements.json`.
- Para sumar una propiedad: agregarla en `core/schema.py` **y** en `tools/build_dataset.py`.
- Colores: **nada de amarillo** en la UI (y nunca la combinación azul + amarillo). Las categorías usan
  paletas definidas en `ui/theme.py`; si una categoría pide un tono cálido, usar naranja/ámbar oscuro.
- Inspiración de arquitectura y estética: MAGNETO (repo privado `elulikk/magneto`, PySide6): ventana sin
  marco, splash animada, buscador Ctrl+K, más contraste entre zonas.
- Performance: arrancar rápido (carga lazy, sin pandas en runtime), pintar la tabla con widgets livianos
  o `QPainter`, sin recalcular estilos en cada hover.
- Cada cambio suma entrada en `CHANGELOG.md` (Keep a Changelog en español, emojis ✨ 🔧 🐛 🗑️), en el mismo commit.
- Commits en español, rama `main`. Las subsesiones trabajan en su rama/worktree y no tocan archivos de otra pieza.
