# Roadmap — Mendeleev

## Pendiente

### Presentación de la interfaz

- [x] **Splash única y con identidad completa**: la comprobación de instancia única ocurre antes de crear la splash; la fábrica `Splash.show_unique()` reutiliza la visible si el flujo de arranque la pide otra vez. El pie muestra Tiniebla Studio y la versión actual, con divisor adaptado a pergamino y a los temas oscuro/claro.
- [x] **Lectura de rótulos secundarios**: tonos `text_faint` ajustados por tema para ganar contraste sin competir con títulos ni valores principales (oscuro `#8993a5`, claro `#6b7280`, pergamino `#705d45`).
- [x] **Cinta más compacta y ordenada**: márgenes internos de grupos 12→9 px, separación entre controles 8→6 px y alto del encabezado 4→3 px; pestaña activa marcada con línea de acento. Ayudas de Comparar, Laboratorio y Radiactividad limitadas a 220–245 px y envueltas en dos líneas cuando hay espacio, para que el texto no ensanche la cinta.
- [x] **Temperatura en una sola fila**: seis presets compactos en un selector en línea; slider 320→220 px mínimo, spinbox 110→100 px y resumen flexible desde 150 px. El selector se limpia al editar manualmente para que la referencia visible siga siendo correcta.
- [x] **Botones principales más bajos**: alto mínimo 52→44 px, relleno vertical 6→3 px e ícono de 28 px conservado.
- [x] **Tarjeta de propiedades más densa sin achicar los datos**: 4 px menos de aire por encabezado de grupo; el espaciado de las filas queda intacto. Las ayudas resumidas de la cinta conservan el paso a paso en sus tooltips.
- [x] **Pestañas secundarias alineadas con el tema**: Laboratorio y los widgets genéricos usan fondo, borde y radios comunes; Radiactividad conserva su pestaña mayor pero comparte el acento de selección de 2 px.

### UI pergamino (ideas y pendientes)
> Ideas sueltas y detalles vistos al usarla: ver `MEJORAS.md`.

- [x] **Emparejar el pergamino**: vara y papel en las mismas proporciones que la imagen, sin sobresalir hacia el panel lateral, esquina de arriba sin hueco, que tape los encabezados de la tabla y el lacre anclado a la esquina del papel.
- [x] **Ventanas flotantes movibles** (pergamino y búsqueda hechos; la comparación es un panel fijo): arrastrar desde la vara o el borde y recordar la posición.
- [x] **Cerrar con ✕ visible** sobre el sello de lacre, con resalte al pasar el mouse, igual en todas las flotantes.
- [x] Pergamino del elemento más angosto en pantallas chicas: se angosta hasta 352 px, pasa las fichas a una columna y achica el nombre para que nada quede cortado. (Correr la tabla al abrirlo queda como idea.)
- [x] Leyenda y casilla explicativa ocultables (Vista → «Sobre la tabla»).
- [x] Revisar íconos a pluma y botones de papel en los temas Oscuro y Claro (el papel solo se aplica en Pergamino; los íconos se ven bien).
- [x] Rendimiento del papel: medido, 1,8 ms por cuadro de la animación (sobra margen); no hace falta WebP ni más caché.
- [x] **Cinta colapsada por defecto**: arrancar con la cinta cerrada (solo las pestañas) para ver la tabla casi a pantalla completa; clic en una pestaña la despliega encima. Guardar la preferencia.
- [x] 🐛 **La ventana parpadea al abrir el visor 3D la primera vez**: se cierra unos segundos y vuelve. Sospecha: es el primer `QOpenGLWidget`/`QQuickWidget` que se suma a una ventana ya visible, y Qt recrea la ventana nativa. Probar con un widget OpenGL invisible creado antes de `show()`, o con el visor en una ventana propia.
- [ ] Ícono de la app pintado (pergamino con lacre): falta generar la imagen (prompt en `MEJORAS.md` → «Imágenes por generar»).
- [x] **Marco ornamental** en la hoja exportada (opción del diseño + preset «Pergamino»). El diálogo de exportar sigue oscuro: es una herramienta y el marco ahí no suma.
- [x] Animar la apertura y el cierre con el **pergamino enrollado** (`assets/pergamino/enrollado.png`).
- [x] Hover y apretado de los botones de papel con imágenes propias (hoy cambia el color del texto).
- [x] Ícono a pluma en el botón Tema (sol, luna o rollo según el tema al que pasa).
- [ ] Íconos a pluma para Copiar texto/imagen y Comparar: faltan dibujos que encajen (cámara o marco para «imagen», balanza para «comparar», hoja con texto para «copiar texto»).
- [x] El ícono del átomo pierde contraste sobre el botón rojo «Ver en 3D»: versión clara.

### Radiactividad

- [x] **Experimento de Rutherford** (lámina de oro): animación, modelos Rutherford/Thomson, zoom al núcleo e histograma contra la teoría.
- [ ] Rutherford: dispersión en 3D con azimut real y lámina de espesor variable (dispersión múltiple).

### Laboratorio (idea)

Una mesa de laboratorio donde elegís elementos (o compuestos), los mezclás y ves qué reacción pasa.

- [x] **Mesa de mezcla**: arrastrar elementos desde la tabla (o buscarlos en el estante del laboratorio) a un recipiente; elegir cantidades y condiciones (temperatura, presión, catalizador, chispa). Hasta 4 reactivos.
- [x] **Motor de reacciones**: decir si reaccionan, el producto, la ecuación balanceada y el tipo (síntesis, combustión, redox, ácido-base…), con energía/entalpía cuando se sepa. Arrancar con un catálogo curado de reacciones conocidas en un JSON propio (generado por `tools/`, como `elements.json`) y, para lo que no esté, una predicción simple por valencias/electronegatividad marcada como «estimada».
- [x] **Animación de la reacción**: burbujas, cambio de color, llama, precipitado o explosión según el caso; sin amarillo (llamas en naranja/ámbar oscuro).
- [x] **Ficha del resultado** en pergamino: producto, fórmula, estado a esa temperatura, usos y avisos de peligro (las mezclas peligrosas se muestran con advertencia, nunca como receta).
- [x] **Historial / cuaderno** de experimentos guardado entre sesiones.
- [ ] Más reacciones en el catálogo (`tools/build_reactions.py`; ya sumados hidróxido de cobre celeste, AgCl con HCl, acetato de sodio y la combustión de metano, propano y alcohol; faltan): más precipitados de colores (yoduro de plomo es amarillo: no va; hidróxido de cobre celeste, sulfuro de cobre negro), electrólisis.
- [ ] Mezclas de más de dos reactivos fuera del catálogo (hoy solo se estiman pares).
- [ ] A futuro: ver las moléculas del producto en el visor 3D.

### Radiactividad

Una ventana propia (pestaña de la cinta o Ctrl+R) para hacer decaer materiales y ver pasar el tiempo.

- [x] **Datos de decaimiento** (`tools/build_decay.py` → `data/decay.json`): modos con su fracción y el hijo de cada uno para 2.858 nucleidos radiactivos (α, β⁻, β⁺, CE, emisiones de partículas, racimos; la fisión espontánea sin hijo único).
- [x] **Motor** (`core/decay.py`, con pruebas en `tests/test_decay.py`): λ, actividad, cadenas hasta el isótopo estable con ramas, Bateman analítico estable, Monte Carlo exacto por átomo, datación C-14 y U–Pb, blindaje α/β/γ por material y ley de la inversa del cuadrado.
- [x] **Decaimiento**: muestra de átomos animada con destellos α/β/γ, play/pausa con velocidades (tiempo real o décadas por segundo), deslizador logarítmico de s a miles de millones de años, «+ 1 vida media», N(t) de toda la cadena, actividad, masa y contador Geiger (clic sonoro opcional).
- [x] **Cadenas** sobre la carta de nucleidos N–Z, **Radiación** (fuente, blindajes, distancia), **Datación** (radiocarbono y uranio–plomo).
- [ ] **Rutherford**: la pestaña ya está; el panel lo trae otra pieza (`ui/radio/rutherford.py`).
- [x] **Dosis equivalente** en la pestaña Radiación: reparto en sievert entre α, β y γ con los factores w_R (α ×20), fuente afuera (la piel muerta frena las α) o respirada/tragada.
- [ ] Ideas: equilibrio secular explicado en la pestaña Decaimiento, dosis absoluta (µSv/h según actividad), energías reales de cada emisión (hoy α 5 MeV, β 1 MeV, γ 1 MeV), isómeros nucleares (TI).

### Explicado para cualquiera (Laboratorio y Radiactividad)

Hoy el Laboratorio y la Radiactividad hablan como un libro de química: quien no sabe química entiende un
20–30 %. Meta: que lo entienda un chico de 10 años, sin perder nada de lo que hay. Primero lo simple y con
analogías; las ecuaciones, fórmulas y números quedan, pero **escondidos en un desplegable** («Ver la
química» / «Ver la física», cerrado de entrada y que recuerda si lo abriste).

- [x] **Capa simple primero en cada ficha**: una frase de qué pasó en palabras de todos los días («Mezclaste
  esto con esto y te dio esto»), el porqué con una analogía y qué ves en la vida real. Debajo, el
  desplegable con la ecuación balanceada, estequiometría, entalpía, tipo de reacción, etc.
  Hecho en el Laboratorio (2026-12-15): `core/explain.py` arma la frase, la analogía por tipo de reacción
  (plantillas, sirven también para las estimadas), qué se ve y el calor; «▸ Ver la química» guarda el estado en
  `lab/ver_quimica`. Las fichas de Radiactividad tienen su propio ítem más abajo.
- [x] **Laboratorio**: texto simple + analogía para las 62 reacciones del catálogo, guardado en
  `data/reactions.json` (campos nuevos en `tools/build_reactions.py`, que valide que ninguna quede sin
  texto). Para las estimadas, una plantilla según el tipo (síntesis: «se juntan y forman algo nuevo, como
  piezas de Lego que encajan»; combustión: «se queman con el oxígeno del aire y largan calor»;
  ácido-base: «se anulan entre ellos, como el agua apaga el fuego»…).
  Avance (2026-12-16): campo `simple` en el JSON, que la app usa antes que la plantilla; hechas las **15
  síntesis**. Avance (2026-12-18): hechos los **15 desplazamientos** (metales con agua o ácido y desplazamiento
  simple en solución). Avance (2026-12-20): las **62 entradas del catálogo** ya tienen explicación
  propia, incluidas combustiones, oxidaciones, precipitados, neutralizaciones, descomposiciones,
  redox y disolución. `build_reactions.py` valida que ninguna supere 360 caracteres ni quede sin puntuación.
  Revisado (2026-12-21): son 59 con texto propio; las 3 «Sin reacción» (cobre u oro con ácido, oro con oxígeno)
  usan la frase general de «no se llevan» más su nota.
- [x] **Radiactividad**, cada pestaña con su versión simple: decaimiento (vida media = «cada tanto tiempo
  se va la mitad, como un pochoclo que explota de a uno sin saber cuál sigue»), cadenas («una escalera que
  el átomo baja hasta quedar tranquilo»), radiación (α = «pelota de bowling: pega fuerte pero la frena un
  papel»; β = «bolita»; γ = «luz que atraviesa casi todo»), datación, sievert y Rutherford («tirar pelotas
  de ping-pong contra una pared de papel y que alguna rebote»). Avance (2026-12-20): sumadas frases de
  entrada para Decaimiento y Rutherford, y analogía de escalera para Cadenas. Radiación y Datación ya
  tienen explicación en palabras comunes; siguen pendientes el glosario y el modo Simple/Completo.
  Hecho (2026-12-21): tarjeta arriba de las cinco pestañas (`ui/radio/simple_card.py`, textos en
  `core/explain_radio.py`) con la analogía y «▸ Ver la física» cerrado de entrada, recordado y compartido entre
  pestañas (`radio/ver_fisica`). Decaimiento y Cadenas hablan del isótopo elegido.
  - [x] La nota de «Conteos por ángulo» de Rutherford todavía habla en fm y MeV: pasarla a palabras simples y
    llevar los números al desplegable.
    Hecho (2026-12-23): `explain_radio.rutherford_note`; los números salen debajo de la nota con «Ver la física» abierto.
- [ ] **Glosario con un clic**: las palabras difíciles (isótopo, mol, ion, catalizador, núcleo, entalpía)
  subrayadas; al pasar el mouse, una explicación de una línea.
- [ ] **Modo de explicación** en la cinta o el menú: «Simple» (de entrada) / «Completo» (abre todos los
  desplegables), recordado entre sesiones.
- [ ] Revisar los textos con alguien que no sepa química (el usuario hace de testeo: si no se entiende a la
  primera, se reescribe).

### Átomos en 3D (idea)

Una escena 3D donde ponés 3 o 4 átomos de los elementos que quieras y los ves «vivos»: núcleo con protones
y neutrones, electrones girando, y cómo reaccionan, vibran o decaen. Se apoya en el visor OpenGL que ya
existe (`ui/viewer3d/`, que hoy muestra la muestra del elemento) o en `QtQuick3D`.

- [x] **Átomo en 3D**: núcleo armado con esferitas (protones rojos, neutrones grises) según Z y N del
  isótopo, y electrones girando en sus capas (modelo de Bohr: es el que se entiende, aclarando en el
  desplegable que en realidad son nubes/orbitales; opción para ver las nubes). Cámara orbital, zoom y
  velocidad de giro. Para núcleos grandes (uranio: 238 partículas) armar el empaquetado una sola vez y
  dibujar con instancias para que no pese.
  Hecho (2026-12-15): pestaña «Átomo» del visor 3D (`ui/viewer3d/atom_view.py`), dibujada con QPainter
  (perspectiva + orden por profundidad + esferitas pre-renderizadas: el uranio son ~330 `drawPixmap` por
  cuadro, liviano; no hizo falta OpenGL con instancias). Modelo en `core/atom.py` (isótopo típico, capas
  desde la configuración, núcleo empaquetado una vez y memoizado), con pruebas. Explicación simple +
  «▸ Ver la física» (`viewer3d/ver_fisica`). Falta:
  - [x] Opción para ver las nubes (orbitales s, p, d, f) en vez de las órbitas de Bohr.
    Hecho (2026-12-17): casilla «Ver las nubes» (se recuerda en `viewer3d/nubes`). `core/atom.py`
    (`subshells`, `orbital_fill` con Hund, `cloud`) arma ~5.000 puntos con la forma angular real de cada
    orbital y radio según la capa; las subcapas llenas de adentro van tenues. Aproximado: sin nodos radiales
    y lóbulos resaltados (ángulo⁴); se aclara en «Ver la física».
  - [x] Elegir el isótopo (hoy muestra el número másico más cercano a la masa atómica).
    Hecho (2026-12-19): desplegable «Isótopo» (`core/atom.py`: `isotope(e, a)`, `isotope_options`, `isotope_tag`, con
    datos de `core/decay.py`): naturales + radiactivos de vida media ≥ 1 h, hasta 12. Se recuerda por elemento
    solo en la sesión. Frase simple sobre isótopos y, en «Ver la física», vida media y modo de decaimiento.
- [x] **Escena con 3 o 4 átomos**: elegirlos desde la tabla (arrastrar casillas, como en el Laboratorio) o
  con un buscador; cada uno con su etiqueta. Botón para sacarlos o cambiar el isótopo.
  Hecho (2026-12-20): pestaña «Escena» del visor 3D (`ui/viewer3d/scene_view.py`), QPainter como «Átomo».
  Átomos en fila (no en ronda: se encimaban), cada uno gira sobre su centro y mide según su radio atómico.
  Falta, para los ítems que siguen: que la escena sea un espacio compartido donde los átomos se acerquen
  (reaccionar) y que la temperatura de la ventana los haga vibrar.
- [x] **Vibrar con la temperatura**: el deslizador de temperatura hace que los átomos se agiten más o menos
  (y se explica en simple: «el calor es que las cosas se muevan»).
  Hecho (2026-12-22): termómetro «Frío — Calor» en la pestaña «Escena», sincronizado con la temperatura de la
  ventana 3D. `core/atom.py` (`agitation`, `jitter`): amplitud y ritmo según temperatura, estado y peso, sin que
  los vecinos se toquen. Cada etiqueta dice sólido/líquido/gas.
- [x] **Reaccionar**: si los átomos elegidos forman algo del catálogo del Laboratorio, se acercan, comparten
  o pasan electrones (enlace covalente o iónico animado) y quedan pegados como molécula (H₂O, NaCl,
  CO₂…). Usa el motor de `core/lab.py`; lo que no reacciona rebota.
  Hecho (2026-12-24): botón «⚡ Reaccionar» / «Separar» en la «Escena». `core/bond.py` arma las moléculas
  (catálogo primero, estimación del Laboratorio si el par no está, H₂/O₂/N₂ y halógenos de a pares) y dice qué
  falta; `core/explain_bond.py` lo cuenta en simple + «Ver la física». Iónico: el electrón viaja y aparecen
  Na⁺/Cl⁻; covalente: electrones compartidos girando entre los dos. No mira la temperatura para reaccionar
  (se aclara en la física). Las moléculas se ven de frente, no giran como conjunto.
- [ ] **Decaimiento en vivo**: con un átomo radiactivo (uranio, radón, carbono 14) en la escena, cada tanto
  (al azar, con la vida media acelerada) el núcleo larga una partícula: α (2 protones + 2 neutrones que
  salen volando), β (un electrón y un neutrón que pasa a protón) o un destello γ; el átomo cambia de
  elemento y la etiqueta lo dice («Uranio-238 → Torio-234»). Usa `data/decay.json` y `core/decay.py`.
  Botón «Forzar decaimiento» para no esperar.
- [ ] **Explicación simple** de todo lo que pasa en la escena (ver «Explicado para cualquiera»), con los
  números en el desplegable.
- [ ] Rendimiento: abrir rápido (cargar OpenGL recién al abrir la escena, como hoy el visor) y no trabar la
  interfaz con 4 átomos pesados girando.

### Actualizaciones automáticas estilo ERIK

Que la app avise sola cuando hay versión nueva y se actualice sin cortar el uso, como ERIK. Si algo falla, queda como estaba.

- [x] **Hecho para la copia de git** (como corre hoy, desde el acceso directo): `mendeleev_app/updater.py` + `ui/update_ui.py`. Busca sola a los 20 s y cada 3 h, botón «Actualizar Mendeleev» que aparece solo si hay algo nuevo, novedades sacadas del changelog, copia aparte con `git archive`, dependencias si cambió `requirements.txt`, prueba de arranque y recién ahí `merge --ff-only`. Nunca pisa trabajo: con cambios sin commitear o commits propios sin subir, no actualiza y lo dice. «Buscar actualizaciones» en Acerca de y `ACTUALIZAR_MENDELEEV.bat` de emergencia.
- [x] **Hecho para el `.exe`**: `tools/build_release.py` arma zip + sha256 + `release.json`; la app busca el último release, lo baja con el `curl.exe` de Windows, verifica tamaño y sha256, prueba que arranque (`Mendeleev.exe --smoke`) y lo instala al cerrar con un `.cmd` que guarda `Mendeleev.anterior` y vuelve atrás si falla. Probado de punta a punta con un release local (`MENDELEEV_UPDATE_FEED`).
- [x] **Releases publicados** (2026-12-08: el repo `elulikk/mendeleev` pasó a público y la 0.2.0 es el primer release). Antes era privado y la app instalada no puede ver sus releases sin token. Opciones: hacerlo público o un repo público solo de releases (cambiar `RELEASES_REPO` en `updater.py`). Después: subir `__version__` y correr `tools/publicar_release.py --publicar`.

- **Chequeo solo:** al abrir y después cada 3 h, en segundo plano y sin trabar la interfaz, mirar si hay versión nueva en GitHub (`elulikk/mendeleev`: último release o tag) o en un `version.json` publicado.
- **Prepararla sin cortar el uso:** bajar la versión nueva a una copia aparte (clon/`git pull` en otra carpeta o el zip del release), instalar dependencias (`pip install -r requirements.txt`) y comprobar que esa copia arranca (prueba de humo) antes de tocar la instalación que está en uso.
- **Si corre como `.exe` (PyInstaller):** bajar el zip/instalador del release, verificarlo (tamaño y sha256) y reemplazar al cerrar con un lanzador chico que reabre la app; el `.exe` anterior queda guardado para volver atrás.
- **Botón «Actualizar Mendeleev»** con barra de progreso y las novedades de esa versión (sacadas del changelog de la app).
- **Si algo falla** (descarga, dependencias, prueba de arranque), queda la versión que estaba andando y se avisa en el registro, sin romper nada.
- **Salida de emergencia:** un `ACTUALIZAR_MENDELEEV.bat` por si la app no llega a abrir.
- Las novedades salen de `CHANGELOG.md` (ya existe); `tools/instalar.py` y `tools/build_exe.py` son el lugar natural para el lanzador que reemplaza.
- Referencia: ERIK (`D:\PROYECTOS\_entornos\erik\erik\actualizador.py` + `ui/dialogo_actualizar.py`, y `ACTUALIZAR_ERIK.bat` como salida de emergencia).
