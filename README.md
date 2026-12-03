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

---
San Martín de los Andes, Argentina
