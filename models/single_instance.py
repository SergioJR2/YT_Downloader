"""Permite una sola copia abierta; un segundo intento muestra la que ya existe."""
import getpass
import os
import sys

from PyQt6.QtCore import QLockFile, Qt
from PyQt6.QtNetwork import QLocalServer, QLocalSocket

from .config import LIBS_ROOT

SERVER_NAME = f"YTDownloader-{getpass.getuser()}"


class SingleInstance:
    def __init__(self):
        os.makedirs(LIBS_ROOT, exist_ok=True)
        self.lock = QLockFile(os.path.join(LIBS_ROOT, "app.lock"))
        self.lock.setStaleLockTime(0)   # solo caduca si el proceso ya no existe
        self.server = None
        self.window = None

    def acquire(self):
        return self.lock.tryLock(100)

    def notify_running(self):
        """Pide a la copia abierta que se ponga al frente."""
        if sys.platform == "win32":
            import ctypes
            ctypes.windll.user32.AllowSetForegroundWindow(-1)
        sock = QLocalSocket()
        sock.connectToServer(SERVER_NAME)
        if sock.waitForConnected(1000):
            sock.write(b"show")
            sock.waitForBytesWritten(1000)
            sock.disconnectFromServer()

    def listen(self, window):
        self.window = window
        self.server = QLocalServer(window)
        QLocalServer.removeServer(SERVER_NAME)
        self.server.newConnection.connect(self._show_window)
        self.server.listen(SERVER_NAME)

    def _show_window(self):
        self.server.nextPendingConnection().disconnected.connect(lambda: None)
        w = self.window
        w.setWindowState(
            (w.windowState() & ~Qt.WindowState.WindowMinimized)
            | Qt.WindowState.WindowActive)
        w.show()
        w.raise_()
        w.activateWindow()

    def release(self):
        if self.server is not None:
            self.server.close()
        self.lock.unlock()
