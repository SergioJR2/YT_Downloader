"""Buscar canciones por nombre y elegir cuáles descargar."""
from PyQt6 import sip
from PyQt6.QtCore import QSize, Qt, QUrl
from PyQt6.QtGui import QDesktopServices, QFont, QIcon, QPixmap
from PyQt6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
from PyQt6.QtWidgets import (
    QAbstractItemView, QComboBox, QDialog, QFileDialog, QHBoxLayout, QHeaderView,
    QLabel, QListView, QMessageBox, QPlainTextEdit, QPushButton, QTableWidget,
    QTableWidgetItem, QVBoxLayout,
)

from .downloads import parse_name_list
from .theme import C_ACCENT, C_BG, C_BORDER, C_MUTED, C_SURF2, C_SURF3, C_TEXT
from .workers import SearchThread


def result_label(r):
    """Texto de un resultado: título · canal · duración."""
    parts = [r['title']]
    if r.get('channel'):
        parts.append(r['channel'])
    if r.get('duration'):
        m, s = divmod(int(r['duration']), 60)
        parts.append(f"{m}:{s:02d}")
    return "  ·  ".join(parts)


THUMB_W, THUMB_H = 112, 63      # miniatura de la tabla (16:9)


class SongSearchDialog(QDialog):
    """Pegas nombres (uno por línea), se buscan en YouTube y eliges qué bajar."""

    def __init__(self, parent=None, allow_browser_cookies=False, retire_thread=None):
        super().__init__(parent)
        self.allow_browser_cookies = allow_browser_cookies
        self._retire = retire_thread
        self._thread = None
        self._rows = []     # QComboBox por fila (None si no hubo resultados)
        self._thumbs = {}   # url → QPixmap ya descargada
        self._waiting = {}  # url → [(combo, índice, etiqueta)] esperando la imagen
        self._net = QNetworkAccessManager(self)
        self._net.finished.connect(self._on_thumb)
        self.setWindowTitle("Buscar canciones por nombre")
        self.setMinimumSize(860, 620)
        self.setStyleSheet(f"""
            QDialog {{ background: {C_BG}; }}
            QLabel {{ color: {C_TEXT}; }}
            QPlainTextEdit, QTableWidget, QComboBox {{ background: {C_SURF2};
                border: 1px solid {C_BORDER}; border-radius: 7px; color: {C_TEXT}; }}
            QComboBox QAbstractItemView {{ background: {C_SURF2}; color: {C_TEXT};
                selection-background-color: {C_SURF3}; }}
            QHeaderView::section {{ background: {C_SURF3}; color: {C_TEXT};
                border: none; padding: 6px; }}
            QPushButton {{ background: transparent; color: {C_TEXT};
                border: 1px solid {C_BORDER}; border-radius: 8px; padding: 0 14px; }}
            QPushButton:hover {{ background: {C_SURF3}; border-color: {C_MUTED}; }}
            QPushButton:disabled {{ color: {C_MUTED}; }}
        """)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(10)

        lay.addWidget(QLabel("Escribe o pega los nombres, uno por línea "
                             "(«Artista - Canción» da mejores resultados)."))
        self.edit = QPlainTextEdit()
        self.edit.setPlaceholderText("Queen - Bohemian Rhapsody\nSoda Stereo - De música ligera")
        self.edit.setMaximumHeight(130)
        self.edit.textChanged.connect(self._update_buttons)
        lay.addWidget(self.edit)

        row = QHBoxLayout()
        self.btn_file = self._button("📄  Cargar desde .txt…", self._load_file)
        self.btn_search = self._button("🔍  Buscar", self._toggle_search)
        row.addWidget(self.btn_file)
        row.addStretch()
        row.addWidget(self.btn_search)
        lay.addLayout(row)

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(
            ["Canción buscada", "Miniatura", "Resultado (puedes cambiarlo)"])
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(THUMB_H + 10)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.setColumnWidth(1, THUMB_W + 12)
        self.table.setColumnWidth(0, 220)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.itemChanged.connect(self._update_buttons)
        self.table.itemSelectionChanged.connect(self._update_buttons)
        lay.addWidget(self.table, 1)

        self.lbl_status = QLabel("")
        self.lbl_status.setFont(QFont("Segoe UI", 8))
        self.lbl_status.setWordWrap(True)
        self.lbl_status.setStyleSheet(f"color: {C_MUTED};")
        lay.addWidget(self.lbl_status)

        row = QHBoxLayout()
        self.btn_all = self._button("Marcar todas", lambda: self._check_all(True))
        self.btn_none = self._button("Desmarcar", lambda: self._check_all(False))
        self.btn_open = self._button("▶  Ver en el navegador", self._open_selected)
        btn_cancel = self._button("Cancelar", self.reject)
        self.btn_ok = self._button("↓  Agregar a la cola", self.accept)
        self.btn_ok.setStyleSheet(
            f"QPushButton {{ background: {C_ACCENT}; color: white; border: none; "
            f"border-radius: 8px; padding: 0 18px; font-weight: bold; }}"
            f"QPushButton:disabled {{ background: {C_BORDER}; color: {C_MUTED}; }}")
        for b in (self.btn_all, self.btn_none, self.btn_open):
            row.addWidget(b)
        row.addStretch()
        row.addWidget(btn_cancel)
        row.addWidget(self.btn_ok)
        lay.addLayout(row)
        self._update_buttons()

    def _button(self, text, slot):
        b = QPushButton(text)
        b.setFixedHeight(34)
        b.setAutoDefault(False)     # Enter no debe disparar botones
        b.clicked.connect(lambda _checked=False: slot())
        return b

    # ── Búsqueda ────────────────────────────────────────────────────────
    def _toggle_search(self):
        if self._thread is not None:
            self._stop()
            self.lbl_status.setText("Búsqueda detenida.")
            self._update_buttons()
            return
        names = parse_name_list(self.edit.toPlainText())
        if not names:
            return
        self._rows = []             # antes de vaciar: setRowCount emite señales
        self.table.setRowCount(0)
        self._waiting.clear()
        self._total = len(names)
        self.lbl_status.setText(f"Buscando… 0 de {self._total}")
        self._thread = SearchThread(names, self.allow_browser_cookies)
        self._thread.found.connect(self._on_found)
        self._thread.done.connect(self._on_done)
        self._thread.start()
        self._update_buttons()

    def _on_found(self, name, results, error):
        if self.sender() is not self._thread:
            return      # señal atrasada de una búsqueda ya detenida
        row = self.table.rowCount()
        self.table.insertRow(row)
        item = QTableWidgetItem(name)
        item.setToolTip(name)
        if results:
            combo = QComboBox()
            combo.setSizeAdjustPolicy(
                QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            combo.setView(QListView(combo))     # permite iconos grandes en la lista
            combo.setIconSize(QSize(64, 36))
            thumb = QLabel("🎬")
            thumb.setAlignment(Qt.AlignmentFlag.AlignCenter)
            # El clic pasa a la tabla y selecciona la fila.
            thumb.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            for i, r in enumerate(results):
                combo.addItem(result_label(r), r)
                self._request_thumb(r.get('thumbnail'), combo, i, thumb)
            combo.currentIndexChanged.connect(
                lambda _i, c=combo, t=thumb: self._show_thumb(c, t))
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked)
            self._rows.append(combo)
            self.table.setItem(row, 0, item)
            self.table.setCellWidget(row, 1, thumb)
            self.table.setCellWidget(row, 2, combo)
        else:
            self._rows.append(None)
            self.table.setItem(row, 0, item)
            msg = QTableWidgetItem("✗  " + (error or "Sin resultados"))
            msg.setToolTip(msg.text())
            self.table.setItem(row, 2, msg)
        self.lbl_status.setText(f"Buscando… {row + 1} de {self._total}")
        self._update_buttons()

    # ── Miniaturas ──────────────────────────────────────────────────────
    def _request_thumb(self, url, combo, index, label):
        """Pone la miniatura en segundo plano; cada imagen se baja una sola vez."""
        if not url:
            return
        if url in self._thumbs:
            self._apply_thumb(self._thumbs[url], combo, index, label)
        elif url in self._waiting:
            self._waiting[url].append((combo, index, label))
        else:
            self._waiting[url] = [(combo, index, label)]
            request = QNetworkRequest(QUrl(url))
            request.setTransferTimeout(15000)
            self._net.get(request)

    def _on_thumb(self, reply):
        url = reply.request().url().toString()
        targets = self._waiting.pop(url, [])
        pix = QPixmap()
        if (reply.error() == QNetworkReply.NetworkError.NoError
                and pix.loadFromData(bytes(reply.readAll()))):
            self._thumbs[url] = pix
            for target in targets:
                self._apply_thumb(pix, *target)
        reply.deleteLater()

    def _apply_thumb(self, pix, combo, index, label):
        if sip.isdeleted(combo):    # la tabla se vació con una búsqueda nueva
            return
        combo.setItemIcon(index, QIcon(pix))
        if combo.currentIndex() == index:
            label.setPixmap(self._scaled(pix))

    def _show_thumb(self, combo, label):
        """Actualiza la miniatura al elegir otro resultado."""
        pix = self._thumbs.get(combo.currentData().get('thumbnail'))
        if pix:
            label.setPixmap(self._scaled(pix))
        else:
            label.setText("🎬")

    @staticmethod
    def _scaled(pix):
        return pix.scaled(THUMB_W, THUMB_H, Qt.AspectRatioMode.KeepAspectRatio,
                          Qt.TransformationMode.SmoothTransformation)

    def _on_done(self):
        if self.sender() is not self._thread:
            return
        self._release()
        missing = sum(1 for c in self._rows if c is None)
        text = "Revisa los resultados antes de descargar."
        if missing:
            text += f"  {missing} sin resultados."
        self.lbl_status.setText(text)
        self._update_buttons()

    def _release(self):
        th, self._thread = self._thread, None
        if th is not None and self._retire:
            self._retire(th)    # no destruir un QThread que aún corre

    def _stop(self):
        if self._thread is not None:
            self._thread.cancel()
            self._release()

    def done(self, result):
        self._stop()
        super().done(result)

    # ── Selección ───────────────────────────────────────────────────────
    def selected_items(self):
        """[(título, url)] de las filas marcadas."""
        items = []
        for row, combo in enumerate(self._rows):
            if combo and self.table.item(row, 0).checkState() == Qt.CheckState.Checked:
                r = combo.currentData()
                items.append((r['title'], r['url']))
        return items

    def _check_all(self, checked):
        state = Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked
        for row, combo in enumerate(self._rows):
            if combo:
                self.table.item(row, 0).setCheckState(state)

    def _current_combo(self):
        row = self.table.currentRow()
        return self._rows[row] if 0 <= row < len(self._rows) else None

    def _open_selected(self):
        combo = self._current_combo()
        if combo:
            QDesktopServices.openUrl(QUrl(combo.currentData()['url']))

    def _update_buttons(self, *_):
        if not hasattr(self, 'btn_ok'):
            return
        searching = self._thread is not None
        self.btn_search.setText("■  Detener" if searching else "🔍  Buscar")
        self.btn_search.setEnabled(searching or bool(parse_name_list(self.edit.toPlainText())))
        self.edit.setReadOnly(searching)
        self.btn_file.setEnabled(not searching)
        n = len(self.selected_items())
        self.btn_ok.setText(f"↓  Agregar a la cola ({n})")
        self.btn_ok.setEnabled(n > 0 and not searching)
        self.btn_open.setEnabled(self._current_combo() is not None)

    def _load_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Archivo con nombres", "",
            "Archivos de texto (*.txt);;Todos los archivos (*)")
        if not path:
            return
        try:
            with open(path, encoding='utf-8-sig', errors='replace') as f:
                content = f.read()
        except OSError as e:
            QMessageBox.warning(self, "No se pudo leer el archivo", str(e))
            return
        current = self.edit.toPlainText().rstrip()
        self.edit.setPlainText((current + "\n" if current else "") + content)
