"""Punto de entrada de YT Downloader."""
import os
import subprocess
import sys

from PyQt6.QtWidgets import QApplication

from models.logs import setup_logging
from models.single_instance import SingleInstance
from models.theme import build_palette
from models.window import MainWindow


def main():
    app = QApplication(sys.argv)
    instance = SingleInstance()
    if not instance.acquire():
        instance.notify_running()
        return 0
    setup_logging()
    app.setStyle("Fusion")
    app.setPalette(build_palette())
    window = MainWindow()
    instance.listen(window)
    window.show()
    code = app.exec()
    instance.release()          # antes de reiniciar, para no bloquear la copia nueva
    if app.property("restart"):
        restart()
    return code


def restart():
    env = {**os.environ, 'PYINSTALLER_RESET_ENVIRONMENT': '1'}
    args = [sys.executable] + (sys.argv[1:] if getattr(sys, 'frozen', False) else sys.argv)
    subprocess.Popen(args, env=env)


if __name__ == "__main__":
    sys.exit(main())
