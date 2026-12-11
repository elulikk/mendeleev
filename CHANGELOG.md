# Changelog

Todos los cambios importantes de Mendeleev quedan anotados acá.
Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/).

## [Sin publicar]

### ✨ Agregado
- 🔥 **Laboratorio: combustibles de la casa** en el estante: gas natural (metano), gas envasado de garrafa (propano) y alcohol etílico. Con oxígeno y una chispa arden con llama azul y la ficha muestra su ecuación balanceada, cuánto calor libera cada uno y el aviso de peligro (monóxido de carbono, pérdidas de garrafa, llama invisible del alcohol). «Gas natural + oxígeno» se suma a las ideas para empezar. Ya son 62 reacciones.
- ⚗️ **Laboratorio: 3 reacciones nuevas** en el catálogo: sulfato de cobre + soda cáustica (precipitado celeste de hidróxido de cobre), nitrato de plata + ácido clorhídrico (cloruro de plata) y vinagre + soda cáustica (acetato de sodio). Ahora son 59 reacciones reales, con su ecuación balanceada, energía y aviso de peligro.
- ☢️ **Radiactividad** (pestaña nueva de la cinta o Ctrl+R): una ventana para hacer decaer isótopos y ver pasar el tiempo. Arranca con el elemento elegido en la tabla y lo sigue; también buscás cualquier isótopo («U-238», «Rn-222», «carbono 14») o arrastrás casillas desde la tabla.
  - **Decaimiento**: 400 átomos que cambian de color al decaer, con destellos α (coral), β (azul) y γ (violeta). Play/pausa, velocidades (tiempo real o recorriendo décadas por segundo), deslizador logarítmico de microsegundos a miles de millones de años y «+ 1 vida media». Elegís la cantidad (gramos, moles o átomos) y ves el gráfico de toda la cadena, la actividad en Bq, la masa que queda, el producto final y un **contador Geiger** con aguja y luz (clic sonoro opcional, apagado de entrada).
  - **Cadenas**: la serie dibujada sobre la carta de nucleidos N–Z con flechas α y β, la vida media en cada casilla y las ramas con su porcentaje (²³⁸U → ²⁰⁶Pb, ²³⁵U → ²⁰⁷Pb, ²³²Th → ²⁰⁸Pb, ²³⁷Np…). Un clic en una casilla la elige.
  - **Radiación**: una fuente α, β, γ (o la del isótopo elegido), hasta tres blindajes (papel, piel, agua, aluminio, hormigón, plomo) con su espesor y la distancia; las partículas vuelan y se frenan donde corresponde, y ves qué porcentaje llega al detector.
  - **Datación**: radiocarbono (cuánto C-14 queda → edad) y uranio–plomo (Pb/U → edad), con ejemplos y la curva para cliquear.
  - **Rutherford**: la lámina de oro de Geiger y Marsden, animada. Una fuente dispara partículas α contra una lámina del elemento que elijas (oro por defecto, cualquier Z) y cada una hace un destello verde donde pega en la pantalla circular de sulfuro de zinc. Elegís el modelo (**Rutherford**: núcleo chiquito, o **Thomson**: «pudín de pasas»), la energía de las α (con presets de polonio-210 y radio C′), el ritmo de disparo, y podés pausar, limpiar o tirar una ráfaga de 10.000. El **zoom al núcleo** muestra cómo se curvan las trayectorias (hipérbolas calculadas con la fuerza de Coulomb, que se frenan al acercarse) junto al núcleo a escala, o cómo cruzan casi derechas el átomo de Thomson. Al costado, el **histograma de conteos por ángulo** contra la curva teórica ∝ 1/sin⁴(θ/2) y la de Thomson, los contadores («rebotaron más de 90°: 1 de cada N») y la historia de lo que descubrió Rutherford. Si la α llega a tocar el núcleo (mucha energía o núcleo liviano) avisa que la fórmula deja de valer. Capturas en `capturas/radio/`.
  - Datos nuevos de decaimiento (`data/decay.json`, de `tools/build_decay.py`) y motor propio sin dependencias (`core/decay.py`: Bateman con ramas, Monte Carlo exacto, blindaje), con pruebas (`python -m pytest tests`).
- ⚗️ **Laboratorio** (pestaña nueva de la cinta o Ctrl+L): una mesa donde mezclás elementos y compuestos comunes (agua, vinagre, bicarbonato, ácido clorhídrico, sulfato de cobre, nitrato de plata…) y ves qué pasa. Elegís la cantidad de cada uno, la temperatura, la presión, si hay catalizador o una chispa, y apretás **Mezclar**:
  - Un **matraz animado** muestra la reacción: llama (naranja, violeta, carmín o azul según el elemento), explosión con destello y sacudón, burbujas, espuma que desborda, humo, chispas, precipitado que se asienta, cambio de color o luz enceguecedora.
  - La **ficha del resultado** trae el producto, la ecuación balanceada, el tipo de reacción, cuánta energía libera o absorbe, el **reactivo limitante** y cuánto producto sale (en mol y gramos), su estado a la temperatura elegida, para qué sirve, una curiosidad y el **aviso de peligro** (nunca una receta).
  - **56 reacciones reales del catálogo** (sal de mesa, agua, amoníaco de Haber-Bosch, el volcán de bicarbonato, el árbol de plata, el clavo cobreado, la pasta de dientes de elefante, los metales alcalinos en agua…), cada una con sus condiciones: si falta calor, presión o catalizador, te dice qué falta.
  - Las mezclas que no están en el catálogo se **estiman** (y se marcan así): compuesto por estados de oxidación y electronegatividad, aleaciones si son dos metales (hay que fundirlos), metales con agua o ácido según la serie de reactividad, gases nobles que no reaccionan.
  - **Cuaderno** con tus experimentos, guardado entre sesiones: un clic los vuelve a cargar. «Ideas para probar» sugiere mezclas con lo que tenés en el recipiente y «Proporciones justas» ajusta las cantidades a la ecuación.
  - Con el laboratorio abierto podés **arrastrar casillas de la tabla** al recipiente.
- 📸 `capturas/lab/`, `capturas/pergamino_hierro.png` y `capturas/temperatura.png`: capturas nuevas para la landing (el laboratorio en acción, el pergamino del Hierro y la tabla a 927 °C). La landing de Tiniebla Studio suma las secciones Laboratorio, Muestras en 3D y Descargar.
- ℹ️ **Acerca de renovado** (F1): cabecera con el logo y la versión, créditos, enlaces a la página, al código y para contar un problema, y «Copiar datos del sistema» para pegar en un reporte. **Novedades** por versión, con buscador, colores por tipo de cambio (nuevo, mejorado, corregido) y los detalles técnicos ocultos salvo que los pidas. Pestaña nueva de **Atajos** con todos los del teclado y el mouse. La primera vez que abrís una versión nueva, sus novedades aparecen solas.
- 🔠 **Tamaño de letra** en Vista → Apariencia: Normal, Grande y Muy grande (también con Ctrl+más / Ctrl+menos). Se aplica al instante en toda la app (cinta, ficha lateral, pergamino, comparar, 3D, exportar, Acerca de) y se recuerda.

### 🔧 Cambiado
- 👓 **Letra más grande por defecto** («Grande», +20 %) para leer cómodo en un monitor de 22" a 1080p; los textos más chicos (rótulos de la cinta, fichas del pergamino) suben además un punto.
- 📜 Casilla **«Lámina»** legible en pantalla: con casillas chicas muestra **tres datos grandes** (electronegatividad, punto de fusión y densidad) en vez de los siete microscópicos, con masa y nombre más grandes; la lámina completa vuelve sola cuando la casilla es grande. La casilla explicada muestra lo mismo que se ve en la tabla.
- La ficha lateral se ensancha con la letra y los rótulos largos bajan de renglón en vez de cortar los valores.

## [0.2.0] - 2026-12-08

### ✨ Agregado
- ⟳ **Actualizaciones también en el `.exe`**: la versión instalada busca sola el último release, baja el zip, verifica tamaño y sha256, prueba que la versión nueva arranque y la instala al cerrar o al apretar «Reiniciar» (la anterior queda guardada como `Mendeleev.anterior` y, si algo falla, vuelve sola). `tools/build_release.py` arma el release y `tools/publicar_release.py` lo sube. Los releases salen de `elulikk/mendeleev` en GitHub; la 0.2.0 es la primera.
- 📌 El pergamino del elemento y la búsqueda Ctrl+K **recuerdan dónde los dejaste** aunque cierres la app; doble clic en la vara (o en la barra de la búsqueda) los vuelve a su lugar automático y olvida la posición.
- ⟳ **Actualizaciones solas, estilo ERIK**: Mendeleev mira en GitHub al abrir y cada 3 h; si hay algo nuevo aparece el botón **«Actualizar Mendeleev»** con las novedades. Prepara la versión nueva aparte, la prueba y recién ahí la instala; si algo falla, queda como estaba. Nunca pisa cambios sin guardar. También: «Buscar actualizaciones» en Acerca de y `ACTUALIZAR_MENDELEEV.bat` por si la app no abre.
- 🖼️ Exportar: opción **«Marco ornamental»** (la filigrana a pluma, teñida del color de los títulos) y preset nuevo **«Pergamino»** con papel crema, letra Georgia y colores pastel.
- 👁️ En Vista → «Sobre la tabla» podés **ocultar la leyenda** de colores y la **casilla explicada** de la lámina; se recuerda tu elección.
- 📜 Casilla **«Lámina»** (ahora la de entrada): cada elemento se dibuja como en los afiches escolares, y arriba al centro una casilla grande explica con flechas qué es cada dato (el elemento bajo el mouse o el elegido). Propiedades nuevas: **nombre en latín** y **carácter ácido-base del óxido**.
- 🔍 La búsqueda Ctrl+K se puede **mover** desde su barra de arriba (doble clic la vuelve al centro), se cierra con el lacre ✕ y en el tema pergamino va enmarcada con la filigrana a pluma.
- ℹ️ **Acerca de y Novedades** (F1 o el botón ⓘ de la cinta): nombre, versión, créditos de **Tiniebla Studio** y el registro de cambios dentro de la app, enmarcado con el marco ornamental del tema pergamino.
- 🗂️ **Cinta colapsada por defecto**: arranca solo con las pestañas y la tabla ocupa casi toda la ventana. Un clic en una pestaña despliega la cinta encima (se cierra con un clic afuera o Esc); el botón ⌄/⌃ al lado de las pestañas, o doble clic en una pestaña, la fija abierta o la vuelve a colapsar, y la elección se recuerda.
- ✋ El pergamino del elemento se puede **mover**: arrastralo desde cualquiera de las varas y se queda donde lo dejaste aunque elijas otro elemento; doble clic en una vara lo vuelve a su lugar.
- 🖼️ **Pergamino con imágenes pintadas**: el pergamino del elemento usa varas de madera y papel ilustrados, el botón de cerrar es un sello de lacre, el fondo es papel de verdad (teñido con el color del tema y sin costuras) y la splash muestra la mesa de un alquimista. `tools/prepare_ui_assets.py` achica los originales (que quedan fuera del repo, en `arte/`) a `ui/assets/pergamino/`. Si falta alguna imagen, se dibuja como antes.
- 🪶 Botones grandes de la cinta hechos de papel rasgado, íconos dibujados a pluma (buscar, 3D, exportar, ficha) y filigranas en las esquinas del pergamino.
- 📜 **Estética pergamino de alquimista** (tema nuevo y por defecto): papel envejecido con textura generada (manchas, grano y fibras, sin costuras), tinta sepia, acento rojo lacre, letra Palatino y títulos caligráficos. Las casillas pasan a tonos de tinta vieja con trazo a pluma. Ctrl+T recorre Pergamino → Oscuro → Claro.
- 🪶 **Pergamino del elemento**: un clic en una casilla despliega en ~0,2 s un pergamino con varas de madera, del lado opuesto al elemento para no taparlo. Trae un sello de alquimista con el átomo de Bohr dibujado (los electrones giran hasta su lugar), la historia del elemento, curiosidades («¿Sabías que…?», asociaciones alquímicas como Fe ♂ Marte o Au ☉ Sol) y lo esencial para cualquiera, con íconos y colores: estado, masa, densidad («se hunde en el agua»), a qué temperatura se derrite y hierve («más caliente que la lava»), color, electricidad, magnetismo, radiactividad, abundancia y año de descubrimiento. No es modal: clic en otra casilla lo actualiza, ← → lo recorren, doble clic sigue abriendo el 3D; Esc, ✕ o clic en un lugar vacío lo enrollan.
- 🃏 La tarjeta del elemento arranca con todas las propiedades («Completo») en vez del preset «Básico».
- 🧮 Casilla de la tabla con varios datos: en la barra, «En la casilla» abre un selector con checkboxes (mismo estilo que el de la tarjeta, con presets «Automático», «Esencial» y «Ficha»). La casilla se agranda en alto según la cantidad de datos, sin achicar la tabla más de un 20 %; si no entran, las líneas se achican. La capa estática sigue cacheada (hover sin recalcular). La elección se guarda en las preferencias y la anterior de un solo dato se migra sola.
- 🧾 Casilla del exportador con hasta 60 líneas de datos (cualquier propiedad, con o sin unidad y con etiqueta «Dens.: 7,874 g/cm³»), tamaño de letra por línea, modo «tamaño automático» que reparte el alto de la casilla y modo «ajustar texto» que achica en vez de recortar. Lista reordenable (arrastrar, ▲▼, agregar por grupo o de a una, quitar) y rellenos rápidos «Solo lo esencial», «Básico» y «Ficha completa». Nuevo diseño incluido «Ficha completa · A3» con su ejemplo en `capturas/export/`. Los diseños `.json` viejos abren igual.
- 🧪 Proyecto base en Python 3.13 + PySide6, con venv y estructura `core/`, `ui/` y `export/`.
- 📐 Contrato de datos (`core/schema.py`): más de 60 propiedades agrupadas, con unidades y etiquetas en español.
- 🗃️ Dataset inicial de los 118 elementos, generado con la librería `mendeleev` y los nombres en español de la planilla.
- 🔢 Formato de números argentino (miles con punto, decimales con coma).
- ⚗️ Dataset completo: propiedades mecánicas, eléctricas, magnéticas, críticas, ópticas, color, alótropos, grupo espacial y término fundamental tomados de la planilla, parseados (coma decimal, "×10⁷", "×10⁻⁶") y convertidos a las unidades del contrato.
- ☢️ Isótopos estables, cantidad de isótopos, vida media y modo de decaimiento del isótopo más estable; nuevo `data/isotopes.json` con todos los isótopos por Z.
- ✅ `tools/validate_dataset.py`: chequea los 118 elementos, tipos, rangos plausibles y posiciones únicas en la tabla.
- 🪟 Interfaz principal: ventana sin marco con barra de título propia (arrastrable, doble clic para maximizar, bordes redimensionables), tema oscuro de alto contraste y tema claro (Ctrl+T).
- ⚛️ Splash animada con el logo dibujado a mano; la app arranca en ~0,8 s.
- 🧮 Tabla periódica pintada con QPainter: 118 casillas con Z, símbolo, nombre y un dato a elección; color por categoría o mapa de calor de cualquier propiedad numérica (con leyenda de gradiente y escala logarítmica).
- ✨ Al pasar por la leyenda, los números de grupo o de período se resaltan sus elementos; flechas del teclado para moverte por la tabla.
- 🃏 Tarjeta del elemento con cabecera grande y propiedades agrupadas; selector con presets (Básico, Físico-químico, Completo, Mi selección), buscador y árbol con checkboxes. Se copia como texto o como imagen.
- ⚖️ Comparar de 2 a 4 elementos lado a lado (Ctrl+clic), marcando el valor más alto.
- 🔍 Buscador Ctrl+K / Ctrl+F por nombre, símbolo o número atómico, sin importar las tildes.
- 💾 Recuerda tamaño y posición de la ventana, el último elemento, el tema, el modo de color y las propiedades elegidas.
- 🖨️ Exportador de tablas periódicas a medida (`mendeleev_app/export/`): PDF vectorial, PNG a 150/300/600 dpi, SVG y copiar imagen al portapapeles.
- 🧩 Casilla armable: arriba a la izquierda, arriba a la derecha, centro, debajo del centro y hasta 4 líneas, cada una con cualquier propiedad, con o sin unidad, tamaño y negrita.
- 🎨 Colores por categoría (5 paletas sin amarillo, cada color editable), mapa de calor de cualquier propiedad numérica (2 o 3 colores, escala lineal o logarítmica), por bloque s/p/d/f o por estado a 25 °C; texto con contraste automático.
- 📄 Hoja A4, A3 o Carta, horizontal o vertical, con título, subtítulo, pie, bloque f debajo o integrado (32 columnas) y leyenda con casilla de ejemplo explicada.
- 💾 Diseños guardables y abribles en `.json`, 5 diseños incluidos y el último usado recordado entre sesiones.
- 👀 Vista previa en vivo con zoom (Ctrl + rueda) y redibujo diferido para que no se trabe. También se abre suelto con `python -m mendeleev_app.export`.
- 🖼️ `tools/export_examples.py`: regenera los ejemplos del exportador (PDF, PNG y SVG) en `capturas/export/`.
- 🖼️ Ícono propio (`assets/mendeleev.ico`, de 16 a 256 px) dibujado desde el logo, con una versión simplificada que se lee nítida a 16 px. Se regenera con `tools/make_icon.py`.
- 🪪 Identidad propia ante Windows: AppUserModelID `Tiniebla.Mendeleev`, así la barra de tareas no la agrupa con `python.exe` ni con otras apps Python y se puede anclar; ícono en la ventana, la splash y el exportador.
- 1️⃣ Instancia única: si ya está abierta, abrirla otra vez trae al frente la ventana existente.
- 📦 `tools/build_exe.py`: arma `Mendeleev.exe` con PyInstaller (sin consola, ~60 MB, arranca en ~0,7 s) con ícono y datos de versión, para que el Administrador de tareas muestre «Mendeleev» y no «Python».
- 💻 `tools/instalar.py` y `tools/desinstalar.py`: instalación por usuario en `%LOCALAPPDATA%\Programs\Mendeleev`, accesos directos en el Escritorio y el Menú Inicio (con el AUMID de la app) y entrada en «Aplicaciones instaladas».
- 🌡️ Modo **Temperatura** (Ctrl+3): un slider de 0 a 6.500 K (o °C, con valor exacto editable) y la tabla se repinta en vivo con el estado de cada elemento —sólido, líquido, gas o sin dato— con el conteo de cada uno. Referencias rápidas (cero absoluto, nitrógeno líquido, ambiente, agua hierve, funde el hierro, superficie solar), clic en la leyenda para resaltar un estado y, a la derecha, qué le pasa al elemento elegido. Solo se redibuja la tabla cuando algún elemento cambia de estado. Lógica en `core/temperature.py`.
- 🧊 **Vista 3D de la muestra** (paso 1 de las vistas 3D): material procedural de los 118 elementos (`ui/viewer3d/materials.py`), derivado de color, estado a la temperatura pedida (`core/temperature.py`), categoría, tipo eléctrico y densidad, con un diccionario chico de overrides donde el dato no alcanza (Cu cobrizo, Au dorado, S amarillo, Br rojo pardo…). Python puro, sin Qt.
- 💎 Render por shader (QOpenGLWidget + raymarching, todo por código, sin assets): roca, cubo, esfera/gota, lingote, vaso (con líquido o granallas), matraz con tapón y frasco con tapa; vidrio con reflejos, líquidos que refractan y absorben, gases con partículas animadas, metales con reflejos de estudio. Rotás con el mouse, zoom con la rueda, doble clic reinicia, «Girar solo». Se adapta al tema claro y oscuro.
- 🖱️ Doble clic en un elemento de la tabla abre la vista 3D (señal `elementActivated`); el clic simple y Ctrl+clic siguen igual. Muestra nombre, estado, densidad, punto de fusión y de ebullición, y un campo de temperatura (Galio líquido a 30 °C). En modo Temperatura arranca con la temperatura del slider. El módulo se carga recién al primer doble clic: no suma al arranque.
- 🧩 Registro de vistas (`viewer3d/views.py`): sumar el átomo o la estructura cristalina es registrar otra `ViewSpec`.
- 🖼️ `tools/render_3d_samples.py`: capturas PNG de la muestra de los 12 del prototipo, de los 118 (`--todos`) o de la ventana completa (`--ventana`); funciona sin GPU con llvmpipe.
- 🎀 Ribbon con pestañas **Vista · Temperatura · Elemento · Exportar** y grupos rotulados (colorear por, propiedad del mapa de calor, dato en la casilla, tema, slider de temperatura con referencias, muestra 3D, copiar texto/imagen, comparar, buscar, exportar). Reemplaza a la barra de herramientas; entrar a la pestaña Temperatura activa ese modo.
- 🧊 Botón **Ver en 3D** siempre visible junto a las pestañas (y en Elemento), con atajo F3, además del doble clic en la tabla.

### 🔧 Cambiado
- 🪶 Imágenes más livianas: el papel del pergamino pasa de 940 KB a 110 KB (color en JPG y transparencia aparte) y el fondo usa un tile de 1024 px hecho con la imagen entera, así no se nota que se repite. El arranque no cambia.
- 🏷️ La **leyenda de colores** pasa a su propia franja debajo de los actínidos (categorías en dos filas; estado y mapa de calor con el título a la izquierda) y deja libre el hueco de arriba para la casilla explicada. En Vista → «Sobre la tabla», «Leyenda abajo» la devuelve al hueco de arriba; se recuerda.
- ↥ Cuando sobra mucho alto (por ejemplo, comparando, con la tabla angosta) la tabla sube y queda a la altura del panel en vez de flotar en el medio.
- 🌡️ Los atajos de temperatura (Cero absoluto, Ambiente, Agua hierve…) son papelitos como los botones grandes, con hover y apretado.
- 📜 El pergamino del elemento **aparece enrollado con sus cordeles** y se despliega (y al cerrarlo vuelve a quedar enrollado), con un fundido entre la imagen y las varas.
- 🌙 El botón **Tema** muestra un ícono a pluma del tema al que pasás: sol (claro), luna (oscuro) o rollo (pergamino).
- 🕯️ Splash del pergamino: el título y el subtítulo llevan sombra y el subtítulo es más grande, para leerse bien sobre la ilustración.
- 🪶 Botones de papel con estados propios: al pasar el mouse el papel se oscurece un poco y al apretarlo (o si está activo) se hunde con sombra en los bordes. El átomo de «Ver en 3D» va en tinta clara para verse sobre el rojo.
- 📐 Pergamino emparejado: la vara y el papel respetan las proporciones de la ilustración (el papel centrado, la vara apenas más ancha, sin hueco en las esquinas) y el pergamino es un poco más ancho para que el texto no se corte.
- ❌ El sello de lacre de cerrar ahora lleva una ✕ clara bien visible, está anclado a la esquina del papel y crece al pasar el mouse.
- 🗂️ El panel lateral (ficha completa) arranca oculto: se abre con «Ficha lateral» en la pestaña Vista, Ctrl+I o «Ficha completa» del pergamino, y se recuerda. Al comparar se abre solo y al salir vuelve a como estaba.
- 🖥️ `tools/instalar.py --dev`: accesos directos del Escritorio y del Menú Inicio al código del clon (sin compilar), para ver cada cambio al abrir.
- 🔀 Ramas integradas en `main`: Temperatura, vista 3D y ribbon conviven con las casillas de varios datos («En la casilla ▾» ahora vive en la pestaña Vista del ribbon). Se quedó la versión de casillas con selector multi y casilla que se adapta.
- 🇦🇷 Todo el dataset en español: nombres según la RAE (Flúor, Criptón, Yodo, Teneso, Oganesón…), estructuras cristalinas, descubridores, lugares y origen del nombre.
- 🏷️ Categorías: del Mt al Og pasan a "Propiedades desconocidas"; Lu y Lr quedan como lantánido y actínido.
- 🎯 Electronegatividad con la escala de Pauling revisada (Au 2,54; W 2,36; Pb 2,33) y años de descubrimiento según el reconocimiento de la IUPAC.
- 🔧 Las preferencias pasan a `HKCU\Software\Tiniebla\Mendeleev` (se migran solas desde la ubicación anterior) y todo el código usa la misma identidad de QSettings.

### 🐛 Corregido
- 🖼️ En el `.exe`, la splash no mostraba la ilustración de la mesa del alquimista: faltaba el lector de JPG, que se quitaba para pesar menos.
- Pergamino del elemento en ventanas chicas: se angosta (hasta 352 px), pasa las fichas a una columna, achica el nombre y arranca debajo del lacre, así nada queda cortado a la derecha. En pantallas grandes se ve igual que antes.
- Pergamino del elemento: desaparece el **corte recto** debajo de la vara de arriba; la franja de papel de la vara ahora se funde con el papel.
- 📜 Con la tabla chica (por ejemplo, comparando) la casilla explicada de la lámina ya no se amontona ilegible: se oculta y vuelve la leyenda completa.
- 🧊 En el visor 3D la temperatura tiene botones **−** y **+** claros (de a 5 °C; mantené apretado para seguir) en lugar de las flechitas vacías.
- 🌡️ La caja de temperatura ya no muestra dos rectángulos vacíos donde iban las flechitas (se ajusta con el deslizador, la rueda o ↑ ↓).
- 📜 Los rótulos de la casilla explicada de la lámina ya no se pisan: van parejos a lo alto de la casilla y cada flecha baja o sube hasta su dato.
- 🐛 Abrir el visor 3D por primera vez ya no hace desaparecer la ventana principal unos segundos: Qt la recreaba porque era padre de una ventana con OpenGL; ahora el 3D es una ventana aparte que igual queda delante de la principal.
- 🧊 El exe incluye Qt OpenGL: antes lo dejaba afuera y la vista 3D no abría en la versión instalada.
- 🧹 Se descartan valores incoherentes de la planilla: columnas corridas del Og, Curie en elementos no magnéticos, susceptibilidades en unidades desconocidas, durezas Brinell erróneas (Au, Ag, Pd), conductividad metálica del fósforo y superconductividad del Gd.
- 🔬 Configuración electrónica con el "1" explícito ("4s1"), primera energía de ionización correcta en Mt y Ds, y sin isótopos "estables" falsos (no ligados) de la librería `mendeleev`.
