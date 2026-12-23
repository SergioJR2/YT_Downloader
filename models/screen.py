"""Ajusta el tamaño y la posición de las ventanas a la pantalla."""


def fit_to_screen(window, width, height, reference=None):
    """Limita la ventana al área útil (sin barra de tareas) y la centra."""
    screen = (reference or window).screen()
    if screen is None:
        window.resize(width, height)
        return
    area = screen.availableGeometry()
    w = min(width, area.width() - 24)
    h = min(height, area.height() - 56)   # deja sitio a la barra de título
    window.resize(w, h)
    window.move(area.x() + (area.width() - w) // 2,
                area.y() + max(0, (area.height() - h - 32) // 2))
