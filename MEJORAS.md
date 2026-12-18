# Mejoras — Mendeleev

Ideas y detalles vistos usando la app. Lo que se decide hacer pasa a `ROADMAP.md`.

## Interfaz (pergamino)
- ✅ *(hecho: pergamino y Ctrl+K se mueven y recuerdan dónde quedaron)* **Ventanas flotantes movibles**: el pergamino del elemento, la búsqueda Ctrl+K, la comparación y cualquier panel flotante se tienen que poder arrastrar (desde las varas o el borde) y recordar dónde quedaron. Doble clic en la vara podría volverlo a su lugar automático.
- **Botón de cerrar que se entienda**: el sello de lacre solo no se lee como «cerrar». Ponerle una ✕ bien visible encima del lacre (tinta clara, con un poco de sombra) y que se agrande o brille al pasar el mouse. Aplicarlo igual en todas las ventanas flotantes.
- **Pergamino desparejo** (captura de Cobalto, lado derecho):
  - La vara de arriba sobresale del papel y la perilla queda pegada (o encima) del borde del panel lateral; el papel termina antes que la vara.
  - La esquina de arriba a la derecha del papel muestra el doblez de la imagen original y no calza con la vara: queda un hueco con sombra.
  - El número de columna de la tabla («18») asoma por encima de la vara: el pergamino debería tapar o correr los encabezados.
  - El lacre de cerrar flota suelto, chico y sin alinear con el margen del texto ni con la vara.
  - Arreglo: medir en la imagen dónde arrancan y terminan el papel y la vara, y dibujar todo con las mismas proporciones (la vara un poco más ancha que el papel y centrada, con margen fijo hasta el panel). Anclar el lacre a la esquina del papel, debajo de la vara, más grande y con la ✕ encima.
- **Cinta colapsada por defecto**: arrancar solo con las pestañas, así la tabla se ve casi a pantalla completa; clic en una pestaña la despliega encima y se vuelve a cerrar al elegir. Recordar la preferencia.
- ✅ *(hecho: franja propia debajo de los actínidos; «Leyenda abajo» en Vista)* **Leyenda de categorías** superpuesta a la tabla (arriba, entre el grupo 2 y el 13): con la cinta colapsada hay más lugar; evaluar moverla a una franja propia o achicarla.
- **Casilla explicativa (la de Fe arriba)** tapa parte del espacio libre: que se pueda ocultar o que aparezca solo en «Ayuda».
- **Pergamino del elemento**: tapa columnas de la tabla. Opciones: hacerlo más angosto en pantallas chicas, o correr la tabla al abrirlo.
- **Contraste**: el ícono del átomo casi no se ve sobre el botón rojo «Ver en 3D»; hace falta una versión clara.
- **Botones de papel**: hover y apretado con imagen propia (hoy solo cambia el color del texto). Los botones pequeños (presets de temperatura) podrían usar el mismo papel en chico.
- **Íconos a pluma** para Tema, Copiar texto, Copiar imagen y Comparar (hoy siguen con glifos ⧉ ▣ ⇄ ◐).
- **Marco ornamental** en «Acerca de», la búsqueda Ctrl+K y el exportador.
- **Apertura del pergamino** animada con la imagen del pergamino enrollado.
- **Ícono de la app** pintado (pergamino con lacre y átomo) para la barra de tareas y el acceso directo.
- **Splash**: el subtítulo «Tabla periódica» queda sobre el libro y se lee justo; darle una sombra suave.
- **Tema oscuro**: los íconos a pluma y los botones de papel están pensados para el pergamino; revisar cómo se ven en Oscuro/Claro o usar ahí los glifos.
- ✅ *(hecho: tile de 1024 con la imagen entera)* **Textura del fondo**: la costura ya casi no se nota; si molesta, usar un tile más grande (1024).

## Funciones nuevas
- **Laboratorio**: un lugar para mezclar elementos y ver sus reacciones (producto, ecuación, animación). Pasado a `ROADMAP.md` → «Laboratorio (idea)».
- **Explicado para cualquiera** (2026-12-15): el Laboratorio y la Radiactividad se entienden a medias sin saber química. Todo con analogías y empezando simple («mezclá esto con esto y pasa esto»), que lo entienda un chico de 10 años; ecuaciones y matemática en un desplegable. Pasado a `ROADMAP.md` → «Explicado para cualquiera». Prioridad de la tarea diaria.
- **Átomos en 3D** (2026-12-15): átomo con protones, neutrones y electrones girando; 3 o 4 átomos a elección que vibran, reaccionan, y un uranio que de repente larga una partícula. Pasado a `ROADMAP.md` → «Átomos en 3D (idea)». Prioridad de la tarea diaria.

## Imágenes por generar (Seedream 5.5, 1:1 salvo que diga otra cosa)
Se dejan en `arte/pergamino/` con estos nombres y se corre `tools/prepare_ui_assets.py` (hay que sumar el corte).

- **`iconos2.png` — hoja de 4 íconos para Copiar texto, Copiar imagen, Comparar y la app** (formato 2:1):
  > Hoja de cuatro íconos dibujados a pluma y tinta sepia oscura sobre fondo blanco puro, en una fila, bien separados y del mismo tamaño, estilo grabado antiguo de tratado de alquimia del siglo XVIII, trazo fino con sombreado de líneas cruzadas, sin color, sin texto, sin marco. De izquierda a derecha: 1) una hoja de pergamino con renglones escritos y una pluma apoyada en diagonal; 2) un pequeño cuadro con marco ornamentado que contiene un paisaje simple; 3) una balanza de platillos antigua, equilibrada, con un platillo en cada lado; 4) un frasco redondo de laboratorio con un átomo estilizado dentro. Cada ícono centrado en su cuarto, sin sombras proyectadas, contornos limpios, alto contraste.
- **`icono_app.png` — ícono de Mendeleev para la barra de tareas y el escritorio**:
  > Ícono de aplicación cuadrado con esquinas redondeadas: un pergamino enrollado de papel envejecido color crema, atado con un cordel y cerrado con un sello de lacre rojo oscuro que lleva grabado un átomo con tres órbitas; detrás, una tabla periódica apenas sugerida en tinta sepia. Ilustración detallada estilo grabado antiguo coloreado a mano, luz cálida suave, fondo marrón oscuro liso, sin texto, legible en tamaño chico, composición centrada que ocupa casi todo el cuadro. Sin amarillo.

## Errores
- **Parpadeo al abrir el visor 3D la primera vez**: la ventana principal se cierra unos segundos y vuelve. Probable causa: el primer widget OpenGL que se agrega a una ventana ya visible obliga a Qt a recrear la ventana nativa. Solución a probar: crear un `QOpenGLWidget` oculto antes del primer `show()`, o abrir el visor en una ventana aparte.

## Rendimiento
- ✅ *(hecho: JPG + alfa aparte, 110 KB)* `papel.png` pesa ~940 KB: probar WebP con alfa o bajarlo a 480 px de ancho.
- El papel del pergamino se reescala en cada cuadro de la animación de apertura: cachear una versión ya escalada al ancho.

## Hecho
- 2026-12-18 — Laboratorio: texto simple propio para los 15 desplazamientos del catálogo (7 metales con agua, 5 con ácido y los 3 en solución: clavo en sulfato de cobre, cinc, árbol de plata), cada uno con su analogía; prueba que exige texto en todos los desplazamientos. Quedan 29 con la plantilla. Por qué: toca «Explicado para cualquiera» (la corrida anterior fue de «Átomos en 3D»); la plantilla decía «el juego de la silla» igual para el litio que flota que para el cesio que explota.
- 2026-12-17 — Vista 3D → Átomo: casilla «Ver las nubes» que cambia las órbitas de Bohr por las nubes de los orbitales (s bola celeste, p lóbulos magenta, d verde, f violeta), con puntos según la forma angular real y la capa, núcleo en el medio y leyenda por tipo. Texto simple propio (el ventilador que se ve como una mancha) y la física (|ψ|², l → s/p/d/f, Hund) en el desplegable. Captura nueva `atomo_nubes.png` (carbono). Por qué: siguiente sub-ítem de «Átomos en 3D» (prioridad del usuario; la corrida anterior fue de «Explicado para cualquiera»).
- 2026-12-16 — Laboratorio: texto simple propio (campo `simple` en `data/reactions.json`) para las 15 síntesis del catálogo, con una analogía distinta cada una; `tools/build_reactions.py` valida largo y punto final y avisa cuántas siguen con la plantilla (44). Prueba que exige texto en todas las síntesis. Por qué: segundo ítem de «Explicado para cualquiera» (prioridad del usuario, alterna con «Átomos en 3D»); la plantilla por tipo decía lo mismo para sodio + cloro que para xenón + flúor.
- 2026-12-15 — Vista 3D → pestaña «Átomo»: núcleo con protones y neutrones del isótopo típico (uranio-238 = 238 esferitas) y electrones girando en sus capas, con rotación, zoom, velocidad y explicación simple + «▸ Ver la física» cerrado. QPainter con esferitas pre-renderizadas en vez de OpenGL (alcanza y anda en cualquier equipo). Por qué: primer ítem de «Átomos en 3D» (prioridad del usuario, alterna con «Explicado para cualquiera»).
- 2026-12-15 — Laboratorio: la ficha arranca con la capa simple (frase «Mezclaste X con Y y te dio Z», analogía según el tipo de reacción, qué ves y si suelta o chupa calor) y la ecuación, energía y estequiometría quedan en «▸ Ver la química», cerrado de entrada y recordado. Lógica en `core/explain.py`, con pruebas que exigen analogía para las 62 reacciones. Por qué: primer ítem de «Explicado para cualquiera» (prioridad del usuario): la ficha hablaba como un libro de química.
- 2026-12-14 — Mapa de calor: arrastrar sobre la barra de colores filtra por rango (atenúa el resto, muestra el rango y cuántos elementos son, manijas para ajustar, clic o Esc para sacarlo). Inversa de la escala en `core/standing.py` (`value_at`), con pruebas. Por qué: el mapa mostraba colores, pero para saber «cuáles pasan los 18 g/cm³» había que ir casilla por casilla.
- 2026-12-13 — Comparar: barrita debajo de cada magnitud que ubica el valor entre todos los elementos (con el puesto al pasar el mouse) y casilla «Solo diferencias», que se recuerda. Lógica en `core/standing.py`, con pruebas. Por qué: la comparación era una lista larga de números sueltos; no se veía si 19,3 g/cm³ es mucho o poco ni en qué se distinguen dos elementos parecidos.
- 2026-12-12 — Búsqueda Ctrl+K por datos, no solo por nombre: latín («aurum»), categoría («gases nobles»), estado, grupo/período/bloque, descubridor, lugar y año, combinables («gas radiactivo»). Cada fila dice por qué apareció y, con el campo vacío, hay ejemplos para cliquear. Lógica en `core/finder.py`, con pruebas. Por qué: es la herramienta más usada y solo servía si ya sabías el nombre.
- 2026-12-11 — Radiactividad → Radiación: sección «Daño en el cuerpo (sievert)» con barra que reparte la dosis equivalente entre α, β y γ (energía típica × factor w_R de ICRP 103) y selector «fuente afuera / respirada o tragada». Afuera las α no cruzan la piel muerta; adentro dominan (~98 %). El panel lateral ahora desplaza si no entra a lo alto. Por qué: estaba en las ideas del roadmap de Radiactividad y explica lo que la pestaña dejaba suelto: por qué una α que frena un papel es la más peligrosa si se respira.
- 2026-12-10 — Laboratorio: combustión de gas natural (metano), garrafa (propano) y alcohol etílico, con los tres combustibles nuevos en el estante y «Gas natural + oxígeno» en las ideas para empezar. Por qué: el roadmap pedía combustiones de compuestos orgánicos y son las llamas que todos conocen de la cocina; ya son 62 reacciones balanceadas.
- 2026-12-09 — Laboratorio: 3 reacciones nuevas en el catálogo (sulfato de cobre + soda cáustica → hidróxido de cobre celeste, nitrato de plata + HCl → cloruro de plata, vinagre + soda cáustica → acetato de sodio). Por qué: el roadmap pedía más precipitados y neutralizaciones, y antes esas mezclas solo se estimaban. Ya son 59 reacciones; todas balanceadas (lo valida `tools/build_reactions.py`).
- 2026-12-08 — Laboratorio (Ctrl+L): estante, matraz animado, condiciones, ficha con estequiometría, cuaderno y arrastre desde la tabla. Catálogo curado de 56 reacciones en `tools/build_reactions.py` (valida que todas estén balanceadas) y estimación por reglas para el resto. Por qué: era la idea grande pendiente del roadmap. Se hizo en una ventana aparte (no flotante sobre la tabla) para poder arrastrar casillas hacia ella.
- 2026-12-08 — Pergamino emparejado (proporciones de la imagen), lacre con ✕ visible y pergamino movible desde las varas. Por qué: las piezas no calzaban y el sello no se leía como «cerrar».
- 2026-12-08 — Arreglado el parpadeo al abrir el 3D: la ventana principal era padre del visor OpenGL y Qt la recreaba. Ahora el visor no tiene padre, pero sí la principal como dueña (se mantiene delante). Se descartó preparar la principal para OpenGL al arrancar porque sumaba ~400 ms.
- 2026-12-08 — Cinta colapsada por defecto, con despliegue encima de la tabla y botón para fijarla. Por qué: la tabla se lee mejor casi a pantalla completa. Hecho solo en `ribbon.py` para no pisar cambios de otra sesión en `window.py`.
- 2026-12-08 — Acerca de + Novedades (F1 / ⓘ) con el marco ornamental. Por qué: regla de todas las apps (Tiniebla Studio, versión, changelog visible) y faltaba.
- 2026-12-08 — Hover y apretado de los botones de papel (variantes generadas desde la imagen base) e ícono claro en botones rojos. Por qué: no se notaba el estado y el átomo no se veía.
- 2026-12-08 — Búsqueda Ctrl+K movible, con lacre ✕ y marco ornamental. Por qué: pedido de poder mover todas las flotantes y que el cerrar se entienda.
- 2026-12-08 — Splash: sombra en el texto y subtítulo más grande. Por qué: «Tabla periódica» se perdía sobre el libro.
- 2026-12-08 — Lámina: los rótulos de la casilla explicada iban a la altura exacta de cada dato y se pisaban (las filas son más bajas que la letra). Ahora van parejos a lo alto y la flecha va en diagonal al dato.
- 2026-12-08 — Leyenda y casilla explicada ocultables desde Vista → «Sobre la tabla» (se recuerda). Si solo queda la casilla explicada, ocupa toda la zona libre.
- 2026-12-08 — Marco ornamental en la hoja exportada (opción + preset «Pergamino»), con las esquinas de la filigrana enteras (corte de 120 px) y la tabla corrida para no pisarlas.
- 2026-12-08 — Cajas de temperatura: en la cinta sin flechitas (tiene deslizador); en el visor 3D con botones − / + propios (las flechas de Qt con estilo salían como cajas vacías).
- 2026-12-08 — Lámina: con casillas chicas (s < 44 px, p. ej. comparando) no hay casilla explicada y vuelve la leyenda completa.
- 2026-12-08 — La tabla sube cuando sobra alto (comparando) en vez de quedar centrada con un hueco grande arriba.
- 2026-12-08 — Presets de temperatura con el papel de los botones, en chico (borde de 4 px).
- 2026-12-08 — Actualizaciones estilo ERIK para la copia de git (regla de todas las apps). Diferencia con ERIK: este repo es también donde se desarrolla, así que solo hace fast-forward y nunca `stash`/`reset`. Probado en un clon atrasado: actualiza, y se niega con cambios sin commitear o con commits propios. Falta la variante `.exe` (necesita releases).
- 2026-12-08 — Pergamino enrollado al abrir y cerrar: fundido cruzado entre la imagen con cordeles y las varas + papel (el texto aparece recién cuando el papel ya se desplegó). Apertura 420 ms con curva que arranca lenta; cierre 300 ms que termina lento.
- 2026-12-08 — Botón Tema con ícono a pluma (sol / luna / rollo). Copiar y Comparar siguen con glifos hasta tener dibujos que encajen.
- 2026-12-08 — El pergamino y la búsqueda Ctrl+K recuerdan dónde los dejaste también al cerrar y volver a abrir la app (doble clic en la vara/barra borra la posición guardada). Por qué: la idea pedía «recordar dónde quedaron» y solo se recordaba mientras la app estaba abierta. Las capturas automáticas ignoran la posición guardada.
