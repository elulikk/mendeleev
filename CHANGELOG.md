# Changelog

Todos los cambios importantes de Mendeleev quedan anotados acá.
Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/).

## [Sin publicar]

### ✨ Agregado
- 🧪 Proyecto base en Python 3.13 + PySide6, con venv y estructura `core/`, `ui/` y `export/`.
- 📐 Contrato de datos (`core/schema.py`): más de 60 propiedades agrupadas, con unidades y etiquetas en español.
- 🗃️ Dataset inicial de los 118 elementos, generado con la librería `mendeleev` y los nombres en español de la planilla.
- 🔢 Formato de números argentino (miles con punto, decimales con coma).
- 🖨️ Exportador de tablas periódicas a medida (`mendeleev_app/export/`): PDF vectorial, PNG a 150/300/600 dpi, SVG y copiar imagen al portapapeles.
- 🧩 Casilla armable: arriba a la izquierda, arriba a la derecha, centro, debajo del centro y hasta 4 líneas, cada una con cualquier propiedad, con o sin unidad, tamaño y negrita.
- 🎨 Colores por categoría (5 paletas sin amarillo, cada color editable), mapa de calor de cualquier propiedad numérica (2 o 3 colores, escala lineal o logarítmica), por bloque s/p/d/f o por estado a 25 °C; texto con contraste automático.
- 📄 Hoja A4, A3 o Carta, horizontal o vertical, con título, subtítulo, pie, bloque f debajo o integrado (32 columnas) y leyenda con casilla de ejemplo explicada.
- 💾 Diseños guardables y abribles en `.json`, 5 diseños incluidos y el último usado recordado entre sesiones.
- 👀 Vista previa en vivo con zoom (Ctrl + rueda) y redibujo diferido para que no se trabe. También se abre suelto con `python -m mendeleev_app.export`.
