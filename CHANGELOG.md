# Changelog

Todos los cambios importantes de Mendeleev quedan anotados acá.
Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/).

## [Sin publicar]

### ✨ Agregado
- 🧪 Proyecto base en Python 3.13 + PySide6, con venv y estructura `core/`, `ui/` y `export/`.
- 📐 Contrato de datos (`core/schema.py`): más de 60 propiedades agrupadas, con unidades y etiquetas en español.
- 🗃️ Dataset inicial de los 118 elementos, generado con la librería `mendeleev` y los nombres en español de la planilla.
- 🔢 Formato de números argentino (miles con punto, decimales con coma).
- 🪟 Interfaz principal: ventana sin marco con barra de título propia (arrastrable, doble clic para maximizar, bordes redimensionables), tema oscuro de alto contraste y tema claro (Ctrl+T).
- ⚛️ Splash animada con el logo dibujado a mano; la app arranca en ~0,8 s.
- 🧮 Tabla periódica pintada con QPainter: 118 casillas con Z, símbolo, nombre y un dato a elección; color por categoría o mapa de calor de cualquier propiedad numérica (con leyenda de gradiente y escala logarítmica).
- ✨ Al pasar por la leyenda, los números de grupo o de período se resaltan sus elementos; flechas del teclado para moverte por la tabla.
- 🃏 Tarjeta del elemento con cabecera grande y propiedades agrupadas; selector con presets (Básico, Físico-químico, Completo, Mi selección), buscador y árbol con checkboxes. Se copia como texto o como imagen.
- ⚖️ Comparar de 2 a 4 elementos lado a lado (Ctrl+clic), marcando el valor más alto.
- 🔍 Buscador Ctrl+K / Ctrl+F por nombre, símbolo o número atómico, sin importar las tildes.
- 💾 Recuerda tamaño y posición de la ventana, el último elemento, el tema, el modo de color y las propiedades elegidas.
