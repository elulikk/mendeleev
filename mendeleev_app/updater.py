"""Actualizaciones estilo ERIK: buscar, preparar aparte, probar y recién ahí instalar.

Mendeleev corre desde su carpeta de git (el acceso directo abre `pythonw main.py`), así que
la versión nueva sale de `origin/main` en GitHub. Reglas:

- **Solo avanza** (`merge --ff-only`): nunca guarda, pisa ni borra trabajo. Si la carpeta tiene
  cambios sin commitear o commits propios sin subir, no actualiza y lo dice.
- **Prueba antes de instalar:** baja la versión nueva a una carpeta temporal (`git archive`),
  la compila e importa en otro proceso; si no arranca, no se toca nada.
- Si cambian las dependencias (`requirements.txt`) las instala con el pip del venv antes.
- Si corre como `.exe` (PyInstaller) no hay git: por ahora avisa que se actualiza reinstalando.

Este módulo no importa Qt: la interfaz (ui/update_ui.py) lo corre en un hilo.
"""
from __future__ import annotations

import os
import re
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
    if getattr(sys, "frozen", False):
        return "Esta es la versión compilada (.exe): se actualiza reinstalando."
    if not (ROOT / ".git").exists():
        return "Esta copia no es una carpeta de git."
    if not git_exe():
        return "No encuentro git en esta PC."
    return ""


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
