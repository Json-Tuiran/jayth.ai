# Jayth · Copyright (C) 2026 Ing. Jeison Tuiran · Licencia GPL-3.0 (ver LICENSE y MARCA.md)
# SPDX-License-Identifier: GPL-3.0-only
"""¿Existe esta ruta? Sin parar la ventana.

Las del propio equipo se miran al momento. Las de red (\\\\servidor\\carpeta, unidades conectadas) pueden tardar más de diez
segundos en contestar si el servidor está apagado, así que se preguntan en segundo plano y se avisa al saberlo."""
import os, re, sys, time, threading, queue
from PySide6.QtCore import QObject, Signal

AGAIN = 60                       # segundos que vale una respuesta de la red antes de volver a preguntar
_DRIVES = {}


def is_remote(path):
    """¿Está en la red (o en algo que puede tardar en contestar)?"""
    p = str(path)
    if p.startswith(("\\\\", "//")):
        return True
    if sys.platform == "win32":
        d = p[:2].upper()
        if not re.match(r"[A-Z]:$", d):
            return False
        if d not in _DRIVES:
            import ctypes
            _DRIVES[d] = ctypes.windll.kernel32.GetDriveTypeW(d + "\\") == 4        # DRIVE_REMOTE
        return _DRIVES[d]
    return p.startswith(("/mnt/", "/media/", "/net/", "/Volumes/", "/run/user/"))


def _look(path):
    try:
        return "dir" if os.path.isdir(path) else "file" if os.path.exists(path) else ""
    except (OSError, ValueError):
        return ""


def _root(path):
    """\\\\servidor\\carpeta (o Z:\\): si no contesta, no hace falta preguntar por cada archivo."""
    m = re.match(r"[\\/]{2}[^\\/]+[\\/][^\\/]+", path)
    return m.group(0) if m else path[:3] if re.match(r"[A-Za-z]:", path) else None


class Disk(QObject):
    known = Signal(str)          # ya se sabe si existe esa ruta de red

    def __init__(self):
        super().__init__()
        self._net, self._todo, self._worker = {}, queue.Queue(), None

    def kind(self, path):
        """«dir», «file», «» (no existe) o None (es de red y se está mirando: avisa `known`)."""
        if not is_remote(path):
            return _look(path)
        k, when = self._net.get(path, (None, 0))
        if when != -1 and time.time() - when > AGAIN:            # (-1: ya está preguntada)
            self._net[path] = (k, -1)
            self._todo.put(path)
            if self._worker is None:
                self._worker = threading.Thread(target=self._run, daemon=True)
                self._worker.start()
        return k

    def _run(self):
        dead = {}
        while True:
            path = self._todo.get()
            root = _root(path)
            if root and time.time() - dead.get(root, 0) < AGAIN:
                k = ""
            elif root and not _look(root):
                dead[root], k = time.time(), ""
            else:
                k = _look(path)
            self._net[path] = (k, time.time())
            try:
                self.known.emit(path)
            except RuntimeError:             # Jayth se está cerrando
                return


DISK = Disk()
kind = DISK.kind
