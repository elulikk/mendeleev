# Changelog

Todos los cambios importantes de Mendeleev quedan anotados acá.
Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/).

## [Sin publicar]

### ✨ Agregado
- 🧪 Proyecto base en Python 3.13 + PySide6, con venv y estructura `core/`, `ui/` y `export/`.
- 📐 Contrato de datos (`core/schema.py`): más de 60 propiedades agrupadas, con unidades y etiquetas en español.
- 🗃️ Dataset inicial de los 118 elementos, generado con la librería `mendeleev` y los nombres en español de la planilla.
- 🔢 Formato de números argentino (miles con punto, decimales con coma).
- ⚗️ Dataset completo: propiedades mecánicas, eléctricas, magnéticas, críticas, ópticas, color, alótropos, grupo espacial y término fundamental tomados de la planilla, parseados (coma decimal, "×10⁷", "×10⁻⁶") y convertidos a las unidades del contrato.
- ☢️ Isótopos estables, cantidad de isótopos, vida media y modo de decaimiento del isótopo más estable; nuevo `data/isotopes.json` con todos los isótopos por Z.
- ✅ `tools/validate_dataset.py`: chequea los 118 elementos, tipos, rangos plausibles y posiciones únicas en la tabla.

### 🔧 Cambiado
- 🇦🇷 Todo el dataset en español: nombres según la RAE (Flúor, Criptón, Yodo, Teneso, Oganesón…), estructuras cristalinas, descubridores, lugares y origen del nombre.
- 🏷️ Categorías: del Mt al Og pasan a "Propiedades desconocidas"; Lu y Lr quedan como lantánido y actínido.
- 🎯 Electronegatividad con la escala de Pauling revisada (Au 2,54; W 2,36; Pb 2,33) y años de descubrimiento según el reconocimiento de la IUPAC.

### 🐛 Corregido
- 🧹 Se descartan valores incoherentes de la planilla: columnas corridas del Og, Curie en elementos no magnéticos, susceptibilidades en unidades desconocidas, durezas Brinell erróneas (Au, Ag, Pd), conductividad metálica del fósforo y superconductividad del Gd.
- 🔬 Configuración electrónica con el "1" explícito ("4s1"), primera energía de ionización correcta en Mt y Ds, y sin isótopos "estables" falsos (no ligados) de la librería `mendeleev`.
