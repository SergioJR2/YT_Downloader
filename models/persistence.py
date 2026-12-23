"""Guarda y recupera la cola de descargas pendientes entre sesiones.

El archivo es un JSON pequeño en LIBS_ROOT con una lista de tareas (sin estado de
red ni hilos). Se escribe de forma atómica para que un cierre brusco no lo corrompa,
y al leerlo se descartan las entradas inválidas en lugar de fallar.
"""
import json
import logging
import os

from .config import LIBS_ROOT
from .naming import DEFAULT_TEMPLATE, is_safe_folder, normalize_template

log = logging.getLogger("yt_downloader")

QUEUE_FILE = os.path.join(LIBS_ROOT, "queue.json")
QUEUE_VERSION = 1

# Campos que se guardan de cada tarea y su tipo esperado al leerlos.
_FIELDS = {
    'title': str, 'url': str, 'fmt': str, 'quality': str, 'video_quality': str,
    'audio_quality': int, 'output_dir': str, 'speed_limit': int,
    'use_ffmpeg': bool, 'embed_meta': bool,
}
# Campos añadidos después: si faltan en un archivo antiguo, se usa el valor por defecto.
_OPTIONAL = {'name_template': (str, DEFAULT_TEMPLATE), 'folder': (str, ''), 'subs': (str, '')}
_VALID_FORMATS = ('mp4', 'mp3', 'm4a', 'opus', 'srt')


def validate_record(raw):
    """Devuelve un dict limpio con los campos de una tarea, o None si no sirve."""
    if not isinstance(raw, dict):
        return None
    record = {}
    for key, kind in _FIELDS.items():
        value = raw.get(key)
        if kind is int:
            # bool es subclase de int: no vale como número
            if isinstance(value, bool) or not isinstance(value, int):
                return None
        elif not isinstance(value, kind):
            return None
        record[key] = value
    for key, (kind, default) in _OPTIONAL.items():
        value = raw.get(key, default)
        if not isinstance(value, kind):
            return None
        record[key] = value
    if record['fmt'] not in _VALID_FORMATS:
        return None
    # Un archivo editado a mano no debe poder sacar la descarga de su carpeta.
    if normalize_template(record['name_template'])[1] is not None:
        return None
    if record['folder'] and not is_safe_folder(record['folder']):
        return None
    if not record['url'].lower().startswith(('http://', 'https://')):
        return None
    if not record['output_dir']:
        return None
    return record


def save_queue(records, path=QUEUE_FILE):
    """Escribe la lista de tareas. Devuelve True si se guardó."""
    data = {'version': QUEUE_VERSION, 'tasks': list(records)}
    tmp = path + '.tmp'
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
        os.replace(tmp, path)
        return True
    except OSError as e:
        log.warning("No se pudo guardar la cola de descargas: %s", e)
        try:
            os.remove(tmp)
        except OSError:
            pass
        return False


def load_queue(path=QUEUE_FILE):
    """Lee las tareas guardadas. Un archivo ausente o dañado da una lista vacía."""
    try:
        with open(path, encoding='utf-8') as f:
            data = json.load(f)
    except FileNotFoundError:
        return []
    except (OSError, ValueError) as e:
        log.warning("Se ignoró la cola guardada (ilegible): %s", e)
        return []
    if not isinstance(data, dict) or data.get('version') != QUEUE_VERSION:
        log.warning("Se ignoró la cola guardada (versión desconocida).")
        return []
    tasks = data.get('tasks')
    if not isinstance(tasks, list):
        return []
    records = [r for r in (validate_record(t) for t in tasks) if r]
    if len(records) != len(tasks):
        log.info("Se descartaron %d tarea(s) inválidas de la cola guardada.",
                 len(tasks) - len(records))
    return records
