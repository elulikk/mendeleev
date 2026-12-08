"""Actualizaciones estilo ERIK: buscar, preparar aparte, probar y recién ahí instalar.

Mendeleev corre desde su carpeta de git (el acceso directo abre `pythonw main.py`), así que
la versión nueva sale de `origin/main` en GitHub. Reglas:

- **Solo avanza** (`merge --ff-only`): nunca guarda, pisa ni borra trabajo. Si la carpeta tiene
  cambios sin commitear o commits propios sin subir, no actualiza y lo dice.
- **Prueba antes de instalar:** baja la versión nueva a una carpeta temporal (`git archive`),
  la compila e importa en otro proceso; si no arranca, no se toca nada.
- Si cambian las dependencias (`requirements.txt`) las instala con el pip del venv antes.
- Si corre como `.exe` (PyInstaller) no hay git: busca el último release de GitHub (`release.json`
  + zip, ver `tools/build_release.py`), baja el zip con el `curl.exe` de Windows (el .exe no trae
  ssl), verifica tamaño y sha256, lo descomprime al lado de la instalación, prueba que arranque
  (`Mendeleev.exe --smoke`) y lo deja listo. Al cerrar la app, un `.cmd` chico espera a que
  termine, guarda la versión en uso como `Mendeleev.anterior`, pone la nueva y vuelve atrás si algo
  falla. `MENDELEEV_UPDATE_FEED=<carpeta>` usa un release local (para probar sin GitHub).

Este módulo no importa Qt: la interfaz (ui/update_ui.py) lo corre en un hilo.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
import shutil
import subprocess
import sys
import tempfile
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from . import __version__

ROOT = Path(__file__).resolve().parents[1]
REMOTE = "origin/main"
CHECK_EVERY_MS = 3 * 60 * 60 * 1000   # cada 3 h, como ERIK
FIRST_CHECK_MS = 20 * 1000            # la primera, un rato después de abrir
T_GIT, T_FETCH, T_PIP, T_TEST = 30, 120, 600, 180
# de dónde salen los releases del .exe (el repo del código es privado: cambiar acá si se publican
# en otro lado, p. ej. un repo público solo de releases)
RELEASES_REPO = "elulikk/mendeleev"
FEED_ENV = "MENDELEEV_UPDATE_FEED"
UA = "Mendeleev-actualizador"       # sin datos del usuario

Progress = Callable[[float, str], None]     # (0..1, texto)


class UpdateError(RuntimeError):
    pass


@dataclass
class Status:
    available: bool = False
    installed: str = __version__
    remote: str = ""
    commits: list[str] = field(default_factory=list)   # asuntos de los commits nuevos
    news: str = ""                                     # changelog nuevo (markdown)
    blocked: str = ""                                  # por qué no se puede actualizar acá (o "")
    error: str = ""                                    # no se pudo consultar
    release: dict | None = None                        # .exe: el release.json del release nuevo


# ------------------------------------------------------------------ git
def _no_window() -> dict:
    return {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}


def git_exe() -> str | None:
    found = shutil.which("git")
    if found:
        return found
    cand = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Git" / "cmd" / "git.exe"
    return str(cand) if cand.exists() else None


def _git(*args: str, timeout: float = T_GIT) -> subprocess.CompletedProcess:
    git = git_exe()
    if not git:
        raise UpdateError("No encuentro git en esta PC.")
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "LC_ALL": "C"}
    try:
        return subprocess.run([git, "-C", str(ROOT), *args], capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=timeout, env=env, stdin=subprocess.DEVNULL, **_no_window())
    except subprocess.TimeoutExpired as exc:
        raise UpdateError(f"git tardó demasiado ({' '.join(args[:2])}).") from exc


def _ok(*args: str) -> bool:
    return _git(*args).returncode == 0


def can_update_here() -> str:
    """"" si esta instalación se actualiza por git; si no, el motivo."""
    if is_frozen():
        return ""
    if not (ROOT / ".git").exists():
        return "Esta copia no es una carpeta de git."
    if not git_exe():
        return "No encuentro git en esta PC."
    return ""


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def version_of(init_text: str) -> str:
    m = re.search(r'__version__\s*=\s*["\']([^"\']+)', init_text or "")
    return m.group(1) if m else ""


def news_between(changelog_new: str, changelog_old: str) -> str:
    """Las secciones del changelog nuevo que no están en el viejo (o que cambiaron, como «Sin publicar»)."""
    def sections(text: str) -> list[str]:
        return ["## " + s.strip() for s in re.split(r"(?m)^## ", text or "")[1:]]

    old = set(sections(changelog_old))
    fresh = [s for s in sections(changelog_new) if s not in old]
    if not fresh:
        return ""
    # de «Sin publicar», solo las líneas nuevas
    out = []
    old_lines = set((changelog_old or "").splitlines())
    for s in fresh:
        lines = s.splitlines()
        body = [ln for ln in lines[1:] if ln.startswith("###") or (ln.strip() and ln not in old_lines)]
        body = [ln for i, ln in enumerate(body) if not (ln.startswith("###") and
                                                       (i + 1 >= len(body) or body[i + 1].startswith("###")))]
        if body:
            out.append("\n".join([lines[0], *body]))
    return "\n\n".join(out)


# ------------------------------------------------------------------ buscar
def check() -> Status:
    """Trae origin/main y compara. No toca la carpeta de trabajo."""
    if is_frozen():
        return check_exe()
    st = Status()
    st.blocked = can_update_here()
    if st.blocked:
        return st
    r = _git("fetch", "--no-tags", "origin", "main:refs/remotes/origin/main", timeout=T_FETCH)
    if r.returncode != 0:
        st.error = "No se pudo consultar GitHub (¿sin internet?)."
        return st
    behind = _git("rev-list", "--count", f"HEAD..{REMOTE}").stdout.strip()
    if not behind.isdigit() or int(behind) == 0:
        return st
    st.available = True
    st.commits = [ln for ln in _git("log", "--format=%s", f"HEAD..{REMOTE}").stdout.splitlines() if ln][:30]
    st.remote = version_of(_git("show", f"{REMOTE}:mendeleev_app/__init__.py").stdout) or st.installed
    try:
        here = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    except OSError:
        here = ""
    st.news = news_between(_git("show", f"{REMOTE}:CHANGELOG.md").stdout, here)
    st.blocked = blocked_reason()
    return st


def blocked_reason() -> str:
    """Por qué no se puede avanzar sin pisar trabajo (o "")."""
    if _git("status", "--porcelain", "--untracked-files=no").stdout.strip():
        return "Hay cambios sin guardar en la carpeta de Mendeleev (git): commitealos o descartalos y probá de nuevo."
    if not _ok("merge-base", "--is-ancestor", "HEAD", REMOTE):
        return "Esta copia tiene commits propios que no están en GitHub: subilos (push) o integralos a mano."
    branch = _git("rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    if branch != "main":
        return f"La carpeta está en la rama «{branch}», no en main."
    return ""


# ------------------------------------------------------------------ actualizar
def python_console() -> str:
    exe = Path(sys.executable)
    if exe.name.lower() == "pythonw.exe" and (exe.parent / "python.exe").exists():
        return str(exe.parent / "python.exe")
    return str(exe)


def _run(cmd: list[str], cwd: Path, timeout: float, env: dict | None = None) -> tuple[int, str]:
    try:
        r = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=timeout, env=env, stdin=subprocess.DEVNULL, **_no_window())
        return r.returncode, (r.stdout or "") + (r.stderr or "")
    except subprocess.TimeoutExpired:
        return 1, "tardó demasiado"


SMOKE = (
    "import compileall, importlib, os, sys\n"
    "sys.path.insert(0, os.getcwd())\n"
    "if not compileall.compile_dir('mendeleev_app', quiet=1): sys.exit('no compila')\n"
    "from PySide6.QtWidgets import QApplication\n"
    "app = QApplication([])\n"
    "for m in ('mendeleev_app.core.repository', 'mendeleev_app.ui.window', 'mendeleev_app.ui.app'):\n"
    "    importlib.import_module(m)\n"
    "from mendeleev_app.core import repository as repo\n"
    "assert len(repo.load()) == 118, 'faltan elementos'\n"
    "sys.stdout.flush(); os._exit(0)\n"
)


def update(progress: Progress) -> str:
    """Prepara, prueba e instala. Devuelve la versión instalada. Ante cualquier falla, nada cambió."""
    if is_frozen():
        return prepare_exe(progress)
    why = can_update_here() or blocked_reason()
    if why:
        raise UpdateError(why)
    progress(0.05, "Bajando la versión nueva de GitHub…")
    if _git("fetch", "--no-tags", "origin", "main:refs/remotes/origin/main", timeout=T_FETCH).returncode != 0:
        raise UpdateError("No se pudo bajar la versión nueva (¿sin internet?). Mendeleev sigue como estaba.")
    work = Path(tempfile.mkdtemp(prefix="mendeleev_update_"))
    try:
        progress(0.25, "Preparando una copia aparte…")
        zpath = work / "nueva.zip"
        r = _git("archive", "--format=zip", "-o", str(zpath), REMOTE, timeout=T_FETCH)
        if r.returncode != 0:
            raise UpdateError("No se pudo preparar la copia de la versión nueva.")
        copy = work / "copia"
        with zipfile.ZipFile(zpath) as z:
            z.extractall(copy)

        req_new = (copy / "requirements.txt").read_text(encoding="utf-8") if (copy / "requirements.txt").exists() else ""
        req_old = (ROOT / "requirements.txt").read_text(encoding="utf-8") if (ROOT / "requirements.txt").exists() else ""
        if req_new.strip() != req_old.strip():
            progress(0.4, "Instalando dependencias nuevas…")
            code, out = _run([python_console(), "-m", "pip", "install", "--disable-pip-version-check",
                              "-r", str(copy / "requirements.txt")], copy, T_PIP)
            if code != 0:
                raise UpdateError("No se pudieron instalar las dependencias nuevas. Mendeleev sigue como estaba.\n"
                                  + out.strip()[-400:])

        progress(0.6, "Probando que la versión nueva arranque…")
        env = {**os.environ, "QT_QPA_PLATFORM": "offscreen", "PYTHONIOENCODING": "utf-8"}
        env.pop("PYTHONPATH", None)
        code, out = _run([python_console(), "-c", SMOKE], copy, T_TEST, env)
        if code != 0:
            last = out.strip().splitlines()[-1] if out.strip() else f"código {code}"
            raise UpdateError(f"La versión nueva no arranca en esta PC, así que no se instaló.\n{last}")

        progress(0.85, "Instalando…")
        why = blocked_reason()     # por si cambió algo mientras se probaba
        if why:
            raise UpdateError(why)
        r = _git("merge", "--ff-only", REMOTE)
        if r.returncode != 0:
            raise UpdateError("No se pudo avanzar a la versión nueva; Mendeleev sigue como estaba.\n"
                              + (r.stderr or r.stdout).strip()[-300:])
        progress(1.0, "Listo")
        return version_of((ROOT / "mendeleev_app" / "__init__.py").read_text(encoding="utf-8")) or __version__
    finally:
        shutil.rmtree(work, ignore_errors=True)


def restart() -> None:
    """Abre Mendeleev de nuevo apenas se cierre este proceso (la instancia única no deja dos a la vez)."""
    if is_frozen():
        apply_pending(relaunch=True)
        return
    pyw = Path(sys.executable)
    if pyw.name.lower() == "python.exe" and (pyw.parent / "pythonw.exe").exists():
        pyw = pyw.parent / "pythonw.exe"
    waiter = (
        "import ctypes, subprocess, sys\n"
        "k = ctypes.windll.kernel32\n"
        "h = k.OpenProcess(0x00100000, False, int(sys.argv[1]))\n"
        "if h: k.WaitForSingleObject(h, 30000); k.CloseHandle(h)\n"
        "subprocess.Popen([sys.argv[2], sys.argv[3]], cwd=sys.argv[4])\n"
    )
    flags = 0x00000008 | 0x00000200 if sys.platform == "win32" else 0   # DETACHED + NEW_PROCESS_GROUP
    subprocess.Popen([str(pyw), "-c", waiter, str(os.getpid()), str(pyw), str(ROOT / "main.py"), str(ROOT)],
                     creationflags=flags, close_fds=True)


# ================================================================== versión compilada (.exe)
def version_tuple(v: str) -> tuple[int, ...]:
    return tuple(int("".join(ch for ch in part if ch.isdigit()) or 0) for part in (v or "0").split("."))


def install_dir() -> Path:
    """Carpeta de la instalación en uso (la del .exe)."""
    return Path(sys.executable).resolve().parent


def _curl() -> str:
    cand = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "curl.exe"
    return str(cand) if cand.exists() else (shutil.which("curl") or "curl")


def _http_get(url: str, out: Path | None = None, timeout: float = 60) -> tuple[int, bytes]:
    """GET con el curl.exe de Windows. Devuelve (código HTTP, cuerpo) o escribe en `out`."""
    cmd = [_curl(), "-sS", "-L", "--max-time", str(int(timeout)), "-A", UA,
           "-H", "Accept: application/vnd.github+json", "-w", "%{http_code}"]
    cmd += ["-o", str(out)] if out else ["-o", "-"]
    try:
        r = subprocess.run(cmd + [url], capture_output=True, timeout=timeout + 10, stdin=subprocess.DEVNULL,
                           **_no_window())
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise UpdateError("No se pudo conectar (¿sin internet?).") from exc
    body = r.stdout or b""
    code = int(body[-3:]) if body[-3:].isdigit() else 0
    return code, body[:-3]


def _feed() -> str:
    return os.environ.get(FEED_ENV, "").strip()


def _read_release() -> dict:
    """El release.json del último release (con la URL del zip en `_zip`)."""
    feed = _feed()
    if feed and Path(feed).is_dir():
        rel = json.loads((Path(feed) / "release.json").read_text(encoding="utf-8"))
        rel["_zip"] = str(Path(feed) / rel["asset"])
        return rel
    code, body = _http_get(f"https://api.github.com/repos/{RELEASES_REPO}/releases/latest", timeout=30)
    if code in (401, 403, 404):
        raise UpdateError("No hay releases públicos de Mendeleev a los que acceder (todavía).")
    if code != 200:
        raise UpdateError("No se pudo consultar GitHub (¿sin internet?).")
    assets = {a["name"]: a["browser_download_url"] for a in json.loads(body).get("assets", [])}
    if "release.json" not in assets:
        raise UpdateError("El último release no trae release.json.")
    code, body = _http_get(assets["release.json"], timeout=30)
    if code != 200:
        raise UpdateError("No se pudo bajar la descripción del release.")
    rel = json.loads(body)
    if rel.get("asset") not in assets:
        raise UpdateError("Al último release le falta el zip de la app.")
    rel["_zip"] = assets[rel["asset"]]
    return rel


def check_exe() -> Status:
    st = Status()
    try:
        rel = _read_release()
    except (UpdateError, ValueError, KeyError, OSError) as exc:
        st.error = str(exc) if isinstance(exc, UpdateError) else "El release publicado no se entiende."
        return st
    st.remote = rel.get("version", "")
    if version_tuple(st.remote) <= version_tuple(st.installed):
        return st
    st.available = True
    st.release = rel
    st.news = rel.get("notes", "")
    st.commits = []
    if _pending is not None:
        st.blocked = ""   # ya preparada: el diálogo ofrece reiniciar
    return st


_pending: dict | None = None    # versión ya preparada que se instala al cerrar


def staging_dir() -> Path:
    d = install_dir()
    return d.with_name(f"{d.name}.nuevo")


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _download(url: str, dest: Path, size: int, progress: Progress, lo: float, hi: float) -> None:
    if Path(url).exists():                       # feed local
        shutil.copyfile(url, dest)
        progress(hi, "Versión nueva copiada")
        return
    cmd = [_curl(), "-sS", "-L", "-f", "--max-time", "1800", "-A", UA, "-o", str(dest), url]
    proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                            **_no_window())
    while proc.poll() is None:
        got = dest.stat().st_size if dest.exists() else 0
        if size:
            progress(lo + (hi - lo) * min(1.0, got / size),
                     f"Bajando la versión nueva… {got / 1e6:.0f} de {size / 1e6:.0f} MB")
        time.sleep(0.3)
    if proc.returncode != 0:
        raise UpdateError("No se pudo bajar la versión nueva (¿sin internet?). Mendeleev sigue como estaba.")


def prepare_exe(progress: Progress) -> str:
    """Baja, verifica, descomprime al lado y prueba la versión nueva. No toca la instalación en uso."""
    global _pending
    progress(0.03, "Buscando la versión nueva…")
    rel = _read_release()
    if version_tuple(rel.get("version", "")) <= version_tuple(__version__):
        raise UpdateError(f"Mendeleev ya está al día (versión {__version__}).")
    work = Path(tempfile.mkdtemp(prefix="mendeleev_update_"))
    staging = staging_dir()
    try:
        zpath = work / rel["asset"]
        _download(rel["_zip"], zpath, int(rel.get("size", 0)), progress, 0.05, 0.6)
        progress(0.62, "Verificando la descarga…")
        if rel.get("size") and zpath.stat().st_size != int(rel["size"]):
            raise UpdateError("La descarga quedó incompleta. Mendeleev sigue como estaba.")
        if _sha256(zpath) != rel.get("sha256", "").lower():
            raise UpdateError("La descarga no coincide con la publicada (sha256). Mendeleev sigue como estaba.")
        progress(0.7, "Preparando la versión nueva aparte…")
        shutil.rmtree(staging, ignore_errors=True)
        with zipfile.ZipFile(zpath) as z:
            z.extractall(staging)
        exe = staging / Path(sys.executable).name
        if not exe.exists():
            raise UpdateError("Al zip de la versión nueva le falta el programa.")
        progress(0.85, "Probando que la versión nueva arranque…")
        # sin QT_QPA_PLATFORM=offscreen: el .exe no trae ese plugin; --smoke arma la ventana sin mostrarla
        env = {**os.environ, "MENDELEEV_MULTI": "1"}
        env.pop("QT_QPA_PLATFORM", None)
        code, _out = _run([str(exe), "--smoke"], staging, T_TEST, env)
        if code != 0:
            raise UpdateError(f"La versión nueva no arranca en esta PC (código {code}), así que no se instaló.")
        _pending = {"version": rel["version"], "staging": str(staging)}
        progress(1.0, "Lista")
        return rel["version"]
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    finally:
        shutil.rmtree(work, ignore_errors=True)


def pending_version() -> str:
    return _pending["version"] if _pending else ""


def swap_script(pid: int, install: Path, staging: Path, version: str, relaunch: bool) -> str:
    """El .cmd que reemplaza la instalación cuando termina el proceso `pid` (y vuelve atrás si falla)."""
    old = install.with_name(f"{install.name}.anterior")
    exe = install / Path(sys.executable).name
    log = install.with_name(f"{install.name}-actualizacion.log")
    key = r"HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall"
    try:
        from .identity import AUMID
        key += "\\" + AUMID
    except Exception:  # noqa: BLE001
        key = ""
    start = f'start "" "{exe}"' if relaunch else "rem sin reabrir"
    return "\r\n".join([
        "@echo off",
        "setlocal enabledelayedexpansion",
        "chcp 65001 >nul",
        "set n=0",
        ":espera",
        f'tasklist /FI "PID eq {pid}" /NH 2>nul | find "{pid}" >nul && (ping -n 2 127.0.0.1 >nul & goto espera)',
        ":mover",
        f'if exist "{old}" rmdir /s /q "{old}"',
        f'move "{install}" "{old}" >nul 2>&1',
        "if errorlevel 1 (",
        "  set /a n+=1",
        "  if !n! lss 15 (ping -n 2 127.0.0.1 >nul & goto mover)",
        f'  echo %date% %time% no se pudo apartar la version en uso >> "{log}"',
        "  goto fin",
        ")",
        f'move "{staging}" "{install}" >nul 2>&1',
        "if errorlevel 1 (",
        f'  move "{old}" "{install}" >nul 2>&1',
        f'  echo %date% %time% no se pudo poner la version nueva: se volvio a la anterior >> "{log}"',
        "  goto fin",
        ")",
        (f'reg query "{key}" >nul 2>&1 && reg add "{key}" /v DisplayVersion /d "{version}" /f >nul 2>&1'
         if key else "rem sin registro"),
        f'echo %date% %time% actualizada a {version} >> "{log}"',
        ":fin",
        start,
        '(goto) 2>nul & del "%~f0"',
        "",
    ])


def apply_pending(relaunch: bool) -> bool:
    """Deja corriendo el .cmd que instala la versión preparada cuando se cierre la app."""
    global _pending
    if not _pending:
        return False
    staging = Path(_pending["staging"])
    if not staging.exists():
        _pending = None
        return False
    script = Path(tempfile.gettempdir()) / f"mendeleev_instalar_{os.getpid()}.cmd"
    script.write_text(swap_script(os.getpid(), install_dir(), staging, _pending["version"], relaunch),
                      encoding="utf-8")
    flags = (subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP) if sys.platform == "win32" else 0
    subprocess.Popen(["cmd.exe", "/c", str(script)], creationflags=flags, close_fds=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    _pending = None
    return True
