import os

import pytest

from models import naming
from models.downloads import existing_download_names
from models.manager import DownloadManager


@pytest.mark.parametrize('text', [
    '%(title)s', '%(uploader)s - %(title)s', '%(title)s [%(id)s]',
    '%(upload_date>%Y-%m-%d)s - %(title)s', '%(title).50s', '%(uploader)s/%(title)s',
    '%(title)s 100%%',
])
def test_valid_templates(text):
    assert naming.normalize_template(text) == (text, None)


@pytest.mark.parametrize('text', [
    '', '   ', 'solo texto', '../%(title)s', '/abs/%(title)s', 'C:/%(title)s',
    '%(title)s 100%', '%(title)s?', 'a//%(title)s', '%(title)s/', './%(title)s',
    '%(uploader)s', 'x' * 300 + '%(title)s',
])
def test_invalid_templates(text):
    template, err = naming.normalize_template(text)
    assert template is None and err


def test_trailing_extension_is_removed():
    assert naming.normalize_template('%(title)s.%(ext)s')[0] == '%(title)s'


def test_number_prefix_width_grows_with_playlist_size():
    assert naming.number_prefix(3, 9) == '03 - '
    assert naming.number_prefix(3, 120) == '003 - '
    assert naming.number_prefix(1, 1000) == '0001 - '


def test_build_template_numbers_only_when_asked():
    assert naming.build_template('%(title)s', 3, 12, numbered=True) == '03 - %(title)s'
    assert naming.build_template('%(title)s', 3, 12, numbered=False) == '%(title)s'
    assert naming.build_template('%(title)s', 0, 0, numbered=True) == '%(title)s'


def test_sanitize_folder():
    assert naming.sanitize_folder('') == ''
    assert naming.sanitize_folder('...') == 'Playlist'
    safe = naming.sanitize_folder('Rock: lo "mejor"?/\\')
    assert naming.is_safe_folder(safe) and '/' not in safe and ':' not in safe
    assert len(naming.sanitize_folder('x' * 500)) <= naming.MAX_FOLDER_LENGTH


def test_relative_outtmpl_escapes_percent_in_folder():
    assert naming.relative_outtmpl('%(title)s') == '%(title)s.%(ext)s'
    assert naming.relative_outtmpl('%(title)s', '100% rock') == '100%% rock/%(title)s.%(ext)s'


def test_preview_matches_what_ytdlp_produces():
    text, err = naming.preview('%(uploader)s - %(title)s', 'Mi playlist', 3, 12, True)
    assert err is None
    assert text == 'Mi playlist/03 - Artista - Canción de ejemplo.mp3'
    assert naming.preview('%(title)s', '', ext='mp4')[0] == 'Canción de ejemplo.mp4'
    assert naming.preview('nada', '')[1]


def test_real_yt_dlp_path_with_percent_in_folder_and_home(tmp_path):
    from yt_dlp import YoutubeDL
    home = str(tmp_path / '50% hecho')
    rel = naming.relative_outtmpl(naming.build_template('%(title)s', 2, 5, True), '100% rock')
    with YoutubeDL({'quiet': True, 'outtmpl': rel, 'paths': {'home': home}}) as ydl:
        path = ydl.prepare_filename({'title': 'Tema', 'ext': 'mp3', 'id': 'x'})
    assert os.path.normpath(path) == os.path.normpath(
        os.path.join(home, '100% rock', '02 - Tema.mp3'))


def test_existing_names_recognise_numbered_files(tmp_path):
    (tmp_path / 'Lista').mkdir()
    (tmp_path / 'Lista' / '03 - Canción.mp3').write_bytes(b'x')
    plain = existing_download_names(str(tmp_path), 'audio')
    numbered = existing_download_names(str(tmp_path), 'audio', strip_number=True)
    assert 'canción' not in plain
    assert numbered['canción'].endswith('03 - Canción.mp3')


def test_reserved_names_are_per_target_folder():
    mgr = DownloadManager(2, thread_factory=lambda t, c: None)
    mgr.add_task("Tema", "https://y/1", "mp3", "192", "best", 192, "/tmp/x", 0, True,
                 folder="Lista A")
    assert ('audio', 'tema') in mgr.reserved_names(os.path.join("/tmp/x", "Lista A"))
    assert mgr.reserved_names(os.path.join("/tmp/x", "Lista B")) == set()
    assert mgr.reserved_names("/tmp/x") == set()
