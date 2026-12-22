"""Plantillas de nombre de archivo y carpeta por playlist (sin interfaz).

La plantilla del usuario usa los campos de yt-dlp (``%(title)s``, ``%(uploader)s``...)
y se escribe SIN extensión: la app añade ``.%(ext)s``. La carpeta de la playlist y el
número de orden los pone la app (se conocen antes de descargar), así que el nombre
final es ``<carpeta>/<NN - ><plantilla>.<ext>`` dentro de la carpeta de destino.
"""
import re

DEFAULT_TEMPLATE = '%(title)s'
PRESETS = (
    ('Título  (predeterminado)', DEFAULT_TEMPLATE),
    ('Canal - Título', '%(uploader)s - %(title)s'),
    ('Título [ID]', '%(title)s [%(id)s]'),
    ('Fecha - Título', '%(upload_date>%Y-%m-%d)s - %(title)s'),
)
MAX_TEMPLATE_LENGTH = 200
MAX_FOLDER_LENGTH = 80

# %(campo)s con formato opcional; admite paréntesis anidados una vez, p. ej. %(a|(b))s
_FIELD = re.compile(r'%\((?:[^()]|\([^()]*\))*\)[#0\- +]*\d*(?:\.\d*)?[a-zA-Z]')
# Debe quedar algo que distinga un video de otro, o se pisarían entre sí.
_IDENTIFIES = re.compile(r'%\((?:title|fulltitle|id)(?![A-Za-z0-9_])')
_INVALID_LITERAL = re.compile(r'[<>:"|?*\x00-\x1f]')
_EXT_SUFFIX = re.compile(r'\.?%\(ext\)s$')
_NUMBER_PREFIX = re.compile(r'^\d{1,4}\s*-\s+(?P<rest>.+)$')

SAMPLE_INFO = {
    'id': 'dQw4w9WgXcQ', 'title': 'Canción de ejemplo', 'fulltitle': 'Canción de ejemplo',
    'uploader': 'Artista', 'channel': 'Artista', 'upload_date': '20240131',
    'playlist': 'Mi playlist', 'ext': 'mp3',
}


def normalize_template(text):
    """Valida la plantilla escrita por el usuario.

    Devuelve (plantilla_limpia, None) o (None, mensaje_de_error)."""
    template = (text or '').strip()
    template = _EXT_SUFFIX.sub('', template).strip()
    if not template:
        return None, "La plantilla está vacía."
    if len(template) > MAX_TEMPLATE_LENGTH:
        return None, f"La plantilla es demasiado larga (máximo {MAX_TEMPLATE_LENGTH})."
    if not _IDENTIFIES.search(template):
        return None, ("Incluye %(title)s o %(id)s; si no, todos los videos "
                      "tendrían el mismo nombre.")
    # Se quitan los campos para revisar solo el texto literal.
    literal = _FIELD.sub('x', template.replace('%%', ''))
    if '%' in literal:
        return None, "Hay un «%» suelto o un campo mal escrito (usa %(campo)s)."
    if _INVALID_LITERAL.search(literal):
        return None, 'El texto fijo no puede contener < > : " | ? * ni caracteres de control.'
    parts = re.split(r'[\\/]', literal)
    if parts[0] == '' or any(p.strip() in ('.', '..') for p in parts):
        return None, "No se permiten rutas absolutas ni «..»."
    if any(p == '' for p in parts[1:]):
        return None, "Hay un separador de carpeta repetido o al final."
    return template, None


def sanitize_folder(name):
    """Nombre de carpeta seguro para una playlist ('' si no hay nombre)."""
    from yt_dlp.utils import sanitize_filename   # import tardío: ver downloads.py
    safe = sanitize_filename(str(name or '')).strip().rstrip('. ')
    safe = safe[:MAX_FOLDER_LENGTH].rstrip('. ')
    return safe or ('Playlist' if name else '')


def is_safe_folder(folder):
    """True si ``folder`` es un nombre simple (sin rutas) como el que da sanitize_folder."""
    return (isinstance(folder, str)
            and not _INVALID_LITERAL.search(folder)
            and not re.search(r'[\\/]', folder)
            and folder.strip() not in ('.', '..')
            and folder == folder.strip()
            and len(folder) <= MAX_FOLDER_LENGTH)


def number_prefix(index, total):
    """«03 - », con ceros suficientes para el tamaño de la playlist (mínimo 2)."""
    width = max(2, len(str(max(int(total or 0), int(index or 0)))))
    return f"{int(index):0{width}d} - "


def build_template(template, index=0, total=0, numbered=False):
    """Plantilla final de la tarea: la del usuario con el número delante si procede."""
    if numbered and index:
        return number_prefix(index, total) + template
    return template


def relative_outtmpl(template, folder=''):
    """``outtmpl`` de yt-dlp relativo a la carpeta de destino (que se pasa aparte
    en ``paths['home']``, así un «%» en esa ruta no rompe la plantilla)."""
    name = template + '.%(ext)s'
    if folder:
        return folder.replace('%', '%%') + '/' + name
    return name


def preview(template, folder='', index=0, total=0, numbered=False, ext='mp3'):
    """Ejemplo del nombre resultante con datos de muestra. (texto, error|None)."""
    from yt_dlp import YoutubeDL
    tpl, err = normalize_template(template)
    if err:
        return None, err
    rel = relative_outtmpl(build_template(tpl, index, total, numbered), folder)
    try:
        with YoutubeDL({'quiet': True, 'no_warnings': True, 'outtmpl': rel}) as ydl:
            name = ydl.prepare_filename({**SAMPLE_INFO, 'ext': ext})
    except Exception as e:
        return None, f"La plantilla no es válida: {e}"
    if not name:
        return None, "La plantilla no es válida."
    return name.replace('\\', '/'), None


def strip_number_prefix(stem):
    """«03 - Canción» → «Canción»; None si no empieza con número."""
    m = _NUMBER_PREFIX.match(stem)
    return m.group('rest') if m else None
