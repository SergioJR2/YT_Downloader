"""Barra de menú (Archivo, Ajustes, Herramientas, Ayuda) y diálogo de Ajustes."""
from PyQt6.QtCore import Qt, QUrl
from PyQt6.QtGui import QAction, QActionGroup, QDesktopServices, QFont, QKeySequence
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFrame,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from .config import APP_VERSION, GITHUB_REPO, MAX_CONCURRENT
from .naming import PRESETS
from .runtime import find_ffmpeg
from .screen import fit_to_screen
from .services import ytdlp_version
from .theme import C_ACCENT, C_BG, C_BORDER, C_MUTED, C_SURF2, C_SURF3, C_SURFACE, C_TEXT, THEME

_GITHUB_URL = f"https://github.com/{GITHUB_REPO}"


class WindowMenuMixin:
    """Menús de la ventana principal y ventana de Ajustes."""

    # ── Barra de menú ────────────────────────────────────────────────────
    def _build_menu_bar(self):
        bar = self.menuBar()
        bar.setNativeMenuBar(False)
        bar.setStyleSheet(f"""
            QMenuBar {{ background: {C_SURFACE}; color: {C_TEXT};
                border-bottom: 1px solid {C_BORDER}; padding: 2px 6px; }}
            QMenuBar::item {{ background: transparent; padding: 5px 12px; border-radius: 5px; }}
            QMenuBar::item:selected {{ background: {C_SURF3}; }}
            QMenu {{ background: {C_SURFACE}; color: {C_TEXT}; border: 1px solid {C_BORDER};
                padding: 4px; }}
            QMenu::item {{ padding: 6px 28px 6px 20px; border-radius: 5px; }}
            QMenu::item:selected {{ background: {C_SURF3}; }}
            QMenu::item:disabled {{ color: {C_MUTED}; }}
            QMenu::separator {{ height: 1px; background: {C_BORDER}; margin: 4px 8px; }}
        """)

        def act(text, slot, shortcut=None, tip=None):
            a = QAction(text, self)
            a.triggered.connect(lambda _checked=False: slot())
            if shortcut:
                a.setShortcut(QKeySequence(shortcut))
            if tip:
                a.setStatusTip(tip); a.setToolTip(tip)
            return a

        m = bar.addMenu("Archivo")
        m.addAction(act("Cambiar carpeta de descarga…", self._choose_output_dir, "Ctrl+O"))
        m.addAction(act("Descarga masiva de enlaces…", self.load_url_list, "Ctrl+L",
                        tip="Pega una lista de enlaces (o cárgala desde un .txt) y envíalos a la cola."))
        m.addAction(act("Buscar canciones o videos por nombre…", self.search_songs, "Ctrl+B",
                        tip="Pega nombres, revisa las coincidencias en la ventana principal y elige cuáles descargar."))
        m.addAction(act("Abrir carpeta de descargas", self.open_folder, "Ctrl+D"))
        m.addSeparator()
        m.addAction(act("Salir", self.close, "Ctrl+Q"))

        m = bar.addMenu("Ajustes")
        m.addAction(act("Opciones de descarga…", self.show_settings, "Ctrl+,"))
        theme_menu = m.addMenu("Tema")
        group = QActionGroup(self)
        for label, key in (("Oscuro", "dark"), ("Claro", "light")):
            a = QAction(label, self, checkable=True)
            a.setChecked(key == THEME)
            a.triggered.connect(lambda _c=False, k=key: self._change_theme(k))
            group.addAction(a)
            theme_menu.addAction(a)

        m = bar.addMenu("Herramientas")
        self.act_update_ytdlp = act(
            f"Actualizar yt-dlp  (v{ytdlp_version()})", self.update_ytdlp,
            tip="Actualiza yt-dlp y sus componentes. Soluciona la mayoría de errores de YouTube.")
        self.act_app_update = act(
            f"Buscar actualización de la app  (v{APP_VERSION})",
            lambda: self.check_app_update(manual=True),
            tip="Busca una versión nueva de YT Downloader en GitHub (Releases) y la instala.")
        m.addAction(self.act_update_ytdlp)
        m.addAction(self.act_app_update)

        m = bar.addMenu("Ayuda")
        m.addAction(act("Ver versiones en GitHub",
                        lambda: QDesktopServices.openUrl(QUrl(_GITHUB_URL + "/releases"))))
        m.addAction(act("Reportar un problema",
                        lambda: QDesktopServices.openUrl(QUrl(_GITHUB_URL + "/issues"))))
        m.addSeparator()
        m.addAction(act("Acerca de YT Downloader", self.show_about))

    def show_about(self):
        ff = "sí" if find_ffmpeg() else "no"
        QMessageBox.about(
            self, "Acerca de YT Downloader",
            f"<b>YT Downloader</b> v{APP_VERSION}<br>"
            f"yt-dlp v{ytdlp_version()} · ffmpeg disponible: {ff}<br><br>"
            f"<a href='{_GITHUB_URL}'>{_GITHUB_URL}</a>")

    def _change_theme(self, theme):
        self.settings.setValue("theme", theme)
        if theme == THEME:
            return
        r = QMessageBox.question(
            self, "Cambiar tema",
            "El tema se aplica al reiniciar. ¿Reiniciar ahora?\n\n"
            "Las descargas activas se detienen; si «Recordar descargas pendientes» "
            "está activado, vuelven en pausa.")
        if r == QMessageBox.StandardButton.Yes:
            self._restart_app()

    # ── Ajustes ──────────────────────────────────────────────────────────
    def show_settings(self):
        self._update_name_preview()
        fit_to_screen(self._settings_dlg, 680, 720, reference=self)
        self._settings_dlg.show()
        self._settings_dlg.raise_()
        self._settings_dlg.activateWindow()

    def _build_settings_dialog(self):
        """Crea (una sola vez) la ventana de Ajustes. Los controles conservan los
        mismos nombres que antes, así la lógica de la ventana no cambia."""
        dlg = QDialog(self)
        dlg.setWindowTitle("Ajustes · Opciones de descarga")
        dlg.setMinimumSize(320, 360)
        dlg.setStyleSheet(f"""
            QDialog {{ background: {C_BG}; }}
            QLabel {{ color: {C_TEXT}; }}
            QCheckBox {{ color: {C_TEXT}; }}
            QLineEdit {{ background: {C_SURF2}; border: 1px solid {C_BORDER};
                border-radius: 7px; color: {C_TEXT}; padding: 0 8px; min-height: 30px; }}
            QSpinBox, QComboBox {{ background: {C_SURF2}; border: 1px solid {C_BORDER};
                border-radius: 7px; color: {C_TEXT}; padding: 0 8px; min-height: 30px; }}
            QSpinBox::up-button, QSpinBox::down-button {{
                width: 18px; border: none; background: {C_SURF3}; }}
            QComboBox QAbstractItemView {{ background: {C_SURF2}; color: {C_TEXT};
                selection-background-color: {C_SURF3}; }}
        """)
        root = QVBoxLayout(dlg)
        root.setContentsMargins(12, 12, 12, 12); root.setSpacing(10)
        form = QFormLayout(); form.setSpacing(12)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)

        def hint(text):
            h = QLabel(text); h.setFont(QFont("Segoe UI", 7))
            h.setStyleSheet(f"color: {C_MUTED};"); h.setWordWrap(True)
            return h

        def field(widget, note):
            box = QVBoxLayout(); box.setSpacing(3)
            box.addWidget(widget); box.addWidget(hint(note))
            return box

        # Calidad MP3
        self.combo_audio_quality = QComboBox()
        for bitrate in (128, 192, 320):
            self.combo_audio_quality.addItem(f"{bitrate} kbps", bitrate)
        self.combo_audio_quality.setCurrentIndex(
            max(0, self.combo_audio_quality.findData(self.audio_quality)))
        self.combo_audio_quality.currentIndexChanged.connect(self._on_audio_quality)
        form.addRow("Calidad MP3", field(self.combo_audio_quality, "Requiere ffmpeg."))

        # Descargas a la vez
        self.spin_concurrent = QSpinBox()
        self.spin_concurrent.setRange(1, MAX_CONCURRENT)
        self.spin_concurrent.setValue(self.manager.max_concurrent)
        self.spin_concurrent.valueChanged.connect(self._on_concurrent_change)
        form.addRow("Descargas a la vez",
                    field(self.spin_concurrent, f"De 1 a {MAX_CONCURRENT}. Menos = menos carga en PC y red."))

        # Límite de velocidad
        self.spin_speed = QSpinBox()
        self.spin_speed.setRange(0, 102400)
        self.spin_speed.setValue(self.speed_limit)
        self.spin_speed.setSuffix(" KB/s")
        self.spin_speed.setSpecialValueText("Sin límite")
        self.spin_speed.valueChanged.connect(self._on_speed_change)
        form.addRow("Límite de velocidad",
                    field(self.spin_speed, "0 = sin límite. El valor se aplica a cada descarga."))

        # Nombre de archivo y carpetas de playlist
        self.combo_name_template = QComboBox()
        for label, template in PRESETS:
            self.combo_name_template.addItem(label, template)
        self.combo_name_template.addItem("Personalizada…", None)
        self.edit_name_template = QLineEdit(self.name_template)
        self.edit_name_template.setPlaceholderText("%(uploader)s - %(title)s")
        idx = self.combo_name_template.findData(self.name_template)
        self.combo_name_template.setCurrentIndex(
            idx if idx >= 0 else self.combo_name_template.count() - 1)
        self.edit_name_template.setVisible(self.combo_name_template.currentData() is None)
        self.lbl_name_preview = hint("")
        self.combo_name_template.currentIndexChanged.connect(self._on_name_combo_change)
        self.edit_name_template.textChanged.connect(self._on_name_template_change)
        name_box = QVBoxLayout(); name_box.setSpacing(3)
        name_box.addWidget(self.combo_name_template)
        name_box.addWidget(self.edit_name_template)
        name_box.addWidget(self.lbl_name_preview)
        name_box.addWidget(hint(
            "Campos: %(title)s título · %(uploader)s canal · %(id)s ID · "
            "%(upload_date>%Y-%m-%d)s fecha. Sin extensión. Con una plantilla distinta "
            "a la predeterminada, el aviso de «ya existe» solo reconoce el título."))
        form.addRow("Nombre del archivo", name_box)

        self.chk_playlist_folder = QCheckBox("Crear una carpeta por playlist")
        self.chk_playlist_folder.setChecked(self.playlist_folder)
        self.chk_playlist_folder.toggled.connect(self._on_playlist_folder_change)
        self.chk_number_playlist = QCheckBox("Numerar los videos (01 - …)")
        self.chk_number_playlist.setChecked(self.number_playlist)
        self.chk_number_playlist.toggled.connect(self._on_number_playlist_change)
        pl_box = QVBoxLayout(); pl_box.setSpacing(4)
        pl_box.addWidget(self.chk_playlist_folder)
        pl_box.addWidget(self.chk_number_playlist)
        pl_box.addWidget(hint(
            "Solo para videos que vienen de una playlist (también en «varios enlaces»). "
            "El número es la posición en la playlist original."))
        form.addRow("Playlists", pl_box)

        # Subtítulos (solo MP4)
        self.combo_subs = QComboBox()
        for label, value in (("No descargar", ""), ("Español", "es"),
                             ("Inglés", "en"), ("Español e inglés", "es,en")):
            self.combo_subs.addItem(label, value)
        self.combo_subs.setCurrentIndex(max(0, self.combo_subs.findData(self.subs)))
        self.combo_subs.currentIndexChanged.connect(self._on_subs_change)
        form.addRow("Subtítulos", field(
            self.combo_subs,
            "Solo MP4. Se guardan junto al video (.srt; .vtt sin ffmpeg). "
            "Si el autor no subió, se usan los automáticos."))

        # Carátula y metadatos
        self.chk_embed_meta = QCheckBox("Incrustar carátula y metadatos en MP3")
        self.chk_embed_meta.setChecked(self.embed_meta)
        self.chk_embed_meta.toggled.connect(self._on_embed_meta_change)
        form.addRow("Etiquetas", field(
            self.chk_embed_meta,
            "Guarda título, artista (o canal), fecha y la miniatura como carátula. "
            "Requiere ffmpeg; M4A y Opus no se modifican."))

        # ffmpeg
        self.chk_no_ffmpeg = QCheckBox("Omitir ffmpeg")
        self.chk_no_ffmpeg.setChecked(not self.use_ffmpeg)
        self.chk_no_ffmpeg.setEnabled(self._ffmpeg_available)
        self.chk_no_ffmpeg.toggled.connect(self._on_ffmpeg_mode_change)
        form.addRow("ffmpeg", field(
            self.chk_no_ffmpeg,
            "MP4 usará un formato directo (hasta 720p) y MP3 guardará el audio original M4A. "
            "M4A y Opus siempre se descargan sin ffmpeg."
            + ("" if self._ffmpeg_available else "  (ffmpeg no está disponible.)")))

        # Cookies del navegador (opt-in)
        self.chk_browser_cookies = QCheckBox("Usar cookies del navegador si YouTube lo pide")
        self.chk_browser_cookies.setChecked(self.use_browser_cookies)
        self.chk_browser_cookies.toggled.connect(self._on_browser_cookies_change)
        form.addRow("Cookies", field(
            self.chk_browser_cookies,
            "Activado por defecto. Solo se usa cuando YouTube pide verificación; lee la "
            "sesión de Firefox, Edge, Chrome o Brave. Alternativa: cookies.txt junto a la app."))

        # Cola persistente
        self.chk_restore_queue = QCheckBox("Recordar descargas pendientes al cerrar")
        self.chk_restore_queue.setChecked(self.restore_queue)
        self.chk_restore_queue.toggled.connect(self._on_restore_queue_change)
        form.addRow("Cola", field(
            self.chk_restore_queue,
            "Las descargas en cola, en pausa o con error vuelven al abrir la app, en "
            "pausa. Pulsa Reanudar para continuar donde quedaron."))

        form_widget = QWidget()
        form_widget.setLayout(form)
        settings_scroll = QScrollArea()
        settings_scroll.setWidgetResizable(True)
        settings_scroll.setFrameShape(QFrame.Shape.NoFrame)
        settings_scroll.setWidget(form_widget)
        root.addWidget(settings_scroll, 1)
        row = QHBoxLayout(); row.addStretch()
        btn = self._btn_ghost("Cerrar"); btn.setFixedHeight(34)
        btn.clicked.connect(dlg.close)
        row.addWidget(btn)
        root.addLayout(row)
        self._settings_dlg = dlg
