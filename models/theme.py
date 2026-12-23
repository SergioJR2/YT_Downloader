"""Temas claro y oscuro. El tema se lee al arrancar la aplicación."""
from PyQt6.QtCore import QSettings
from PyQt6.QtGui import QColor, QPalette

THEMES = {
    "dark": dict(
        BG="#0d0d14", SURFACE="#14141f", SURF2="#1c1c2e", SURF3="#22223a",
        BORDER="#2a2a40", ACCENT="#e63d3d", ACCENT2="#ff6b35", GOLD="#f5c842",
        ON_GOLD="#111111", TEXT="#f0f0f8", MUTED="#7a7ab4", SUCCESS="#3dba7a",
        ERROR="#ff8080", INFO="#5b8aff"),
    "light": dict(
        BG="#f3f4f8", SURFACE="#ffffff", SURF2="#eef0f5", SURF3="#e1e4ee",
        BORDER="#cfd3e0", ACCENT="#d32f2f", ACCENT2="#d9541e", GOLD="#8a6100",
        ON_GOLD="#ffffff", TEXT="#1b1c28", MUTED="#5c5f7a", SUCCESS="#1c7c4a",
        ERROR="#b3261e", INFO="#2456c9"),
}

THEME = QSettings("YTDownloader", "YTDownloader").value("theme", "dark", type=str)
if THEME not in THEMES:
    THEME = "dark"

_c = THEMES[THEME]
C_BG, C_SURFACE, C_SURF2, C_SURF3 = _c["BG"], _c["SURFACE"], _c["SURF2"], _c["SURF3"]
C_BORDER, C_ACCENT, C_ACCENT2 = _c["BORDER"], _c["ACCENT"], _c["ACCENT2"]
C_GOLD, C_ON_GOLD, C_TEXT, C_MUTED = _c["GOLD"], _c["ON_GOLD"], _c["TEXT"], _c["MUTED"]
C_SUCCESS, C_ERROR, C_INFO = _c["SUCCESS"], _c["ERROR"], _c["INFO"]


def build_palette():
    """Paleta global: cubre los cuadros de mensaje y controles sin estilo propio."""
    pal = QPalette()
    roles = QPalette.ColorRole
    for role, color in (
        (roles.Window, C_BG), (roles.WindowText, C_TEXT), (roles.Base, C_SURFACE),
        (roles.AlternateBase, C_SURF2), (roles.Text, C_TEXT), (roles.Button, C_SURF2),
        (roles.ButtonText, C_TEXT), (roles.ToolTipBase, C_SURFACE),
        (roles.ToolTipText, C_TEXT), (roles.PlaceholderText, C_MUTED),
        (roles.Highlight, C_ACCENT), (roles.HighlightedText, "#ffffff"),
        (roles.Link, C_INFO),
    ):
        pal.setColor(role, QColor(color))
    return pal
