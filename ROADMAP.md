# Roadmap — Mendeleev

## Pendiente

### Actualizaciones automáticas estilo ERIK

Que la app avise sola cuando hay versión nueva y se actualice sin cortar el uso, como ERIK. Si algo falla, queda como estaba.

- **Chequeo solo:** al abrir y después cada 3 h, en segundo plano y sin trabar la interfaz, mirar si hay versión nueva en GitHub (`elulikk/mendeleev`: último release o tag) o en un `version.json` publicado.
- **Prepararla sin cortar el uso:** bajar la versión nueva a una copia aparte (clon/`git pull` en otra carpeta o el zip del release), instalar dependencias (`pip install -r requirements.txt`) y comprobar que esa copia arranca (prueba de humo) antes de tocar la instalación que está en uso.
- **Si corre como `.exe` (PyInstaller):** bajar el zip/instalador del release, verificarlo (tamaño y sha256) y reemplazar al cerrar con un lanzador chico que reabre la app; el `.exe` anterior queda guardado para volver atrás.
- **Botón «Actualizar Mendeleev»** con barra de progreso y las novedades de esa versión (sacadas del changelog de la app).
- **Si algo falla** (descarga, dependencias, prueba de arranque), queda la versión que estaba andando y se avisa en el registro, sin romper nada.
- **Salida de emergencia:** un `ACTUALIZAR_MENDELEEV.bat` por si la app no llega a abrir.
- Las novedades salen de `CHANGELOG.md` (ya existe); `tools/instalar.py` y `tools/build_exe.py` son el lugar natural para el lanzador que reemplaza.
- Referencia: ERIK (`D:\PROYECTOS\_entornos\erik\erik\actualizador.py` + `ui/dialogo_actualizar.py`, y `ACTUALIZAR_ERIK.bat` como salida de emergencia).
