# Roadmap — Mendeleev

## Pendiente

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
