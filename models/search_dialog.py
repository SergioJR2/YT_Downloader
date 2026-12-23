"""Cuadro breve para pegar una lista de nombres que se buscarán en YouTube."""
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
)

from .downloads import parse_name_list
from .theme import C_ACCENT, C_BG, C_BORDER, C_MUTED, C_SURF2, C_SURF3, C_TEXT


class SongNamesDialog(QDialog):
    """Recibe nombres de canciones o videos, uno por línea."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Buscar canciones o videos")
        self.setMinimumSize(320, 360)
        screen = parent.screen() if parent is not None else self.screen()
        if screen is not None:
            available = screen.availableGeometry()
            self.resize(min(560, max(320, available.width() - 48)),
                        min(520, max(360, available.height() - 72)))
        self.setStyleSheet(f"""
            QDialog {{ background: {C_BG}; }}
            QLabel {{ color: {C_TEXT}; }}
            QPlainTextEdit {{ background: {C_SURF2}; border: 1px solid {C_BORDER};
                border-radius: 9px; color: {C_TEXT}; padding: 8px; }}
            QPlainTextEdit:focus {{ border-color: {C_ACCENT}; }}
            QPushButton {{ background: transparent; color: {C_TEXT};
                border: 1px solid {C_BORDER}; border-radius: 8px; padding: 0 14px; }}
            QPushButton:hover {{ background: {C_SURF3}; border-color: {C_MUTED}; }}
            QPushButton:disabled {{ color: {C_MUTED}; }}
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        intro = QLabel(
            "Pega los nombres de canciones o videos, uno por línea. "
            "Puedes cargar la lista desde un archivo .txt."
        )
        intro.setWordWrap(True)
        intro.setFont(QFont("Segoe UI", 9))
        layout.addWidget(intro)

        self.edit = QPlainTextEdit()
        self.edit.setFont(QFont("Segoe UI", 9))
        self.edit.setPlaceholderText(
            "Queen - Bohemian Rhapsody\n"
            "Soda Stereo - De música ligera\n"
            "Video: nombre del canal - título"
        )
        self.edit.textChanged.connect(self._update_count)
        layout.addWidget(self.edit, 1)

        self.lbl_count = QLabel("")
        self.lbl_count.setFont(QFont("Consolas", 8))
        self.lbl_count.setStyleSheet(f"color: {C_MUTED};")
        self.lbl_count.setWordWrap(True)
        layout.addWidget(self.lbl_count)

        file_row = QHBoxLayout()
        self.btn_file = QPushButton("📄  Cargar desde .txt…")
        self.btn_file.setFixedHeight(34)
        self.btn_file.clicked.connect(self._load_file)
        file_row.addWidget(self.btn_file)
        file_row.addStretch()
        layout.addLayout(file_row)

        action_row = QHBoxLayout()
        action_row.addStretch()
        btn_cancel = QPushButton("Cancelar")
        btn_cancel.setFixedHeight(36)
        btn_cancel.clicked.connect(self.reject)
        action_row.addWidget(btn_cancel)
        self.btn_search = QPushButton("Buscar en YouTube")
        self.btn_search.setFixedHeight(36)
        self.btn_search.setDefault(True)
        self.btn_search.setStyleSheet(
            f"QPushButton {{ background: {C_ACCENT}; color: white; border: none; "
            f"border-radius: 8px; padding: 0 16px; font-weight: bold; }}"
            f"QPushButton:disabled {{ background: {C_BORDER}; color: {C_MUTED}; }}"
        )
        self.btn_search.clicked.connect(self.accept)
        action_row.addWidget(self.btn_search)
        layout.addLayout(action_row)
        self._update_count()

    def names(self):
        """Devuelve los nombres únicos en el orden escrito por el usuario."""
        return parse_name_list(self.edit.toPlainText())

    def _update_count(self):
        count = len(self.names())
        self.lbl_count.setText(
            f"{count} nombre{'s' if count != 1 else ''} listo{'s' if count != 1 else ''}"
        )
        self.btn_search.setEnabled(count > 0)

    def _load_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Archivo con nombres", "",
            "Archivos de texto (*.txt);;Todos los archivos (*)")
        if not path:
            return
        try:
            with open(path, encoding='utf-8-sig', errors='replace') as file:
                content = file.read()
        except OSError as error:
            QMessageBox.warning(self, "No se pudo leer el archivo", str(error))
            return
        current = self.edit.toPlainText().rstrip()
        self.edit.setPlainText((current + "\n" if current else "") + content)
