import json

from models.manager import DownloadManager, TaskState
from models.persistence import QUEUE_VERSION, load_queue, save_queue, validate_record

GOOD = {
    'title': 'Canción', 'url': 'https://y/1', 'fmt': 'mp3', 'quality': '192',
    'video_quality': 'best', 'audio_quality': 192, 'output_dir': '/tmp/x',
    'speed_limit': 0, 'use_ffmpeg': True, 'embed_meta': True,
    'name_template': '%(title)s', 'folder': '',
}


def test_roundtrip(tmp_path):
    path = str(tmp_path / "sub" / "queue.json")
    assert save_queue([GOOD], path)
    assert load_queue(path) == [GOOD]
    assert not (tmp_path / "sub" / "queue.json.tmp").exists()


def test_missing_file_is_empty(tmp_path):
    assert load_queue(str(tmp_path / "nada.json")) == []


def test_corrupt_file_is_ignored(tmp_path):
    path = tmp_path / "queue.json"
    path.write_text("{ no es json", encoding="utf-8")
    assert load_queue(str(path)) == []


def test_unknown_version_is_ignored(tmp_path):
    path = tmp_path / "queue.json"
    path.write_text(json.dumps({'version': QUEUE_VERSION + 1, 'tasks': [GOOD]}))
    assert load_queue(str(path)) == []


def test_invalid_records_are_dropped(tmp_path):
    bad = [
        "texto", None,
        {**GOOD, 'fmt': 'exe'},
        {**GOOD, 'url': 'file:///etc/passwd'},
        {**GOOD, 'audio_quality': True},
        {**GOOD, 'output_dir': ''},
        {k: v for k, v in GOOD.items() if k != 'title'},
        {**GOOD, 'name_template': '../%(title)s'},      # intento de salir de la carpeta
        {**GOOD, 'name_template': 'sin campos'},
        {**GOOD, 'folder': '../otra'},
        {**GOOD, 'folder': 'a/b'},
        {**GOOD, 'name_template': 5},
    ]
    path = tmp_path / "queue.json"
    path.write_text(json.dumps({'version': QUEUE_VERSION, 'tasks': bad + [GOOD]}))
    assert load_queue(str(path)) == [GOOD]
    assert all(validate_record(b) is None for b in bad)


def test_extra_fields_are_not_kept():
    assert validate_record({**GOOD, 'extra': 1}) == GOOD


# ── Manager: snapshot / restore ───────────────────────────────────────────

def _mgr():
    return DownloadManager(2, thread_factory=lambda t, c: (_ for _ in ()).throw(
        AssertionError("restore no debe lanzar hilos")))


def test_snapshot_skips_done_and_removing():
    mgr = DownloadManager(2, thread_factory=lambda t, c: None)
    a = mgr.add_task("a", "https://y/a", "mp4", "best", "best", 192, "/tmp", 0, True)
    b = mgr.add_task("b", "https://y/b", "mp3", "192", "best", 192, "/tmp", 0, True)
    c = mgr.add_task("c", "https://y/c", "mp4", "720", "720", 192, "/tmp", 0, True)
    a.state, c.state = TaskState.DONE, TaskState.REMOVING
    snap = mgr.snapshot()
    assert [r['url'] for r in snap] == ["https://y/b"]
    assert validate_record(snap[0]) == snap[0]


def test_restore_creates_paused_tasks_without_starting():
    mgr = _mgr()
    tasks = mgr.restore([GOOD, {**GOOD, 'url': 'https://y/2'}])
    assert [t.state for t in tasks] == [TaskState.PAUSED] * 2
    assert mgr.queued_ids() == [] and not mgr.has_pending()
    mgr.pump()                      # nada que lanzar
    assert len(mgr.tasks) == 2


def test_restore_skips_duplicates_and_resume_all_starts_them():
    started = []


    from PyQt6.QtCore import QObject, pyqtSignal

    class Thread(QObject):
        progress = pyqtSignal(str, float, str, str)
        task_finished = pyqtSignal(str, bool, str)
        def __init__(self, task):
            super().__init__(); started.append(task.id)
        def start(self): pass

    mgr = DownloadManager(2, thread_factory=lambda t, c: Thread(t))
    assert len(mgr.restore([GOOD, GOOD])) == 1
    mgr.resume_all()
    assert len(started) == 1


def test_old_queue_without_naming_fields_still_loads():
    old = {k: v for k, v in GOOD.items() if k not in ('name_template', 'folder')}
    assert validate_record(old) == GOOD


def test_naming_fields_roundtrip_through_snapshot_and_restore():
    mgr = DownloadManager(2, thread_factory=lambda t, c: None)
    mgr.add_task("a", "https://y/a", "mp3", "192", "best", 192, "/tmp/x", 0, True,
                 name_template="03 - %(uploader)s - %(title)s", folder="Mi playlist")
    snap = mgr.snapshot()
    assert snap[0]['name_template'] == "03 - %(uploader)s - %(title)s"
    assert snap[0]['folder'] == "Mi playlist"
    other = DownloadManager(2, thread_factory=lambda t, c: None)
    (task,) = other.restore([validate_record(snap[0])])
    assert task.folder == "Mi playlist" and task.name_template == snap[0]['name_template']
