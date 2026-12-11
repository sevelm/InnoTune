#!/usr/bin/python3 -I
"""Transfer InnoTune settings, saved MPD playlists and their local audio files."""
from __future__ import print_function

import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import urllib.request
from urllib.parse import quote, urlsplit, unquote
import zipfile
import zlib

PREFIX = '.innotune-backup/'
MANIFEST = PREFIX + 'manifest.json'
LISTS = PREFIX + 'playlists/'
MEDIA = PREFIX + 'media/'
ARCHIVE_LIMIT = 128 * 1024 * 1024
CONTENT_LIMIT = 256 * 1024 * 1024
FILE_LIMIT = 8192
RESERVE = 16 * 1024 * 1024
USB = {'mapping.txt', 'mapping_current.txt', '80-usb-audio-id.rules', '90-usb-audio-log-remove.rules'}
LIST_TYPES = {'.m3u', '.m3u8'}
SOUND_TYPES = set('.wav .wave .mp3 .flac .ogg .oga .opus .aac .m4a .aif .aiff .alac .wma .ape .mpc .wv .dsf .dff .mka .mp4 .ac3 .amr .au .snd .spx .tta .mod .s3m .xm .it'.split())
SETTINGS = set(('all_lms_players.txt knx.txt knxcallbacks knxcmd.txt knxdefaultradios.txt knxradios.txt '
                'knxrun.txt lmswa.txt logitechmediaserver.txt logports mpdvolplay.txt netmount.txt '
                'network.txt password.txt sendmail_data.txt udp.txt upnpbridge.xml web_settings.txt wlan.txt '
                'wpa_supplicant.conf gpio/fan_options voiceoutput/voiceoutputvol.txt voiceoutput/voicersskey.txt').split())


def require(condition, message):
    if not condition:
        raise ValueError(message)


def setting(name):
    return name in SETTINGS or name in USB or re.fullmatch(
        r'(?:knxcurrentradio(?:\d\d)?\.txt|settings_player/(?:dev\d\d\.txt|eq/[\w.-]+\.bin|'
        r'oac/oac[\w.-]*|[\w.-]+\.conf)|status_vol_equal/dev\d\d\.txt)', name) is not None


def safe_name(name):
    require(len(name) <= 1024 and '\\' not in name and not any(ord(c) < 32 or ord(c) == 127 for c in name)
            and all(part not in ('', '.', '..') for part in name.split('/')), 'Ungültiger Archivpfad')
    return name


def regular(path):
    flags = os.O_RDONLY | getattr(os, 'O_NONBLOCK', 0) | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_BINARY', 0)
    fd = os.open(str(path), flags)
    handle = os.fdopen(fd, 'rb')
    if not stat.S_ISREG(os.fstat(fd).st_mode):
        handle.close()
        raise ValueError('Keine reguläre Datei')
    return handle


def existing_chain(path, root):
    for parent in reversed([p for p in (path,) + tuple(path.parents) if p != root and root in p.parents]):
        require(not parent.is_symlink(), 'Verknüpfung im Zielpfad')


def model(root):
    tree = root / 'proc/device-tree'
    if (tree / 'model').is_file():
        return (tree / 'model').read_bytes().strip(b'\0\n').decode('utf-8')
    compatible = tree / 'compatible'
    if compatible.is_file() and b'rockchip,rk3288-miniarm' in compatible.read_bytes().split(b'\0'):
        return 'ASUS Tinker Board'
    return ''


def layout(root):
    names = {'playlist_directory': '/var/lib/mpd/playlists', 'music_directory': '/media'}
    conf = root / 'etc/mpd.conf'
    if conf.is_file():
        for line in conf.read_text(encoding='utf-8').splitlines():
            words = shlex.split(line, comments=True)
            if words and words[0] in names:
                require(len(words) == 2, 'Ungültiges MPD-Verzeichnis')
                names[words[0]] = words[1]
    paths = []
    for key in ('playlist_directory', 'music_directory'):
        s = names[key].rstrip('/')
        require(s.startswith('/') and s != '/', 'Absolutes MPD-Verzeichnis erforderlich')
        p = root / safe_name(s[1:])
        existing_chain(p, root)
        paths.append(p)
    return (root / 'opt/innotune/settings', paths[0], paths[1])


def mounts(root):
    """Include bind mounts, even when they share the SD filesystem's device ID."""
    f = root / 'proc/self/mountinfo'
    if not f.exists():
        return set()
    result = set()
    for line in f.read_text(encoding='utf-8', errors='surrogateescape').splitlines():
        point = re.sub(r'\\([0-7]{3})', lambda m: chr(int(m.group(1), 8)), line.split()[4])
        result.add(root / point.lstrip('/'))
    return result


def mounted(path, music, points):
    return any(p in points for p in (path,) + tuple(path.parents) if p == music or music in p.parents)


def reference(line, music_path):
    if not line or line.startswith('#'):
        return None, False
    if re.match(r'^[A-Za-z][A-Za-z\d+.-]*:', line):
        uri = urlsplit(line)
        if uri.scheme.lower() != 'file' or uri.netloc not in ('', 'localhost'):
            return None, True
        line = unquote(uri.path)
    if line.startswith('/'):
        require(line.startswith(music_path + '/'), 'Absoluter lokaler Titel außerhalb des MPD-Musikverzeichnisses')
        line = line[len(music_path) + 1:]
    while line.startswith('./'):
        line = line[2:]
    return safe_name(line), False


def local_refs(data, music_path):
    return [reference(s.strip(), music_path) for s in data.decode('utf-8-sig').splitlines()]


def list_files(folder):
    require(folder.is_dir() and not folder.is_symlink(), 'MPD-Playlistverzeichnis fehlt')
    files = []
    for p in folder.iterdir():
        if p.suffix.lower() in LIST_TYPES:
            require(not p.is_symlink() and p.is_file(), 'Ungültige MPD-Playlist')
            files.append(p)
        elif p.is_file() and not p.name.startswith('.'):
            raise ValueError('Unbekanntes Format im MPD-Playlistverzeichnis')
    return sorted(files)


def fingerprint(data):
    return hashlib.sha256(data).hexdigest()


def inventory(root):
    """Optional LMS inventory for the Loxone integrator, in the legacy CLI format."""
    if root != Path('/'):
        return {}
    extra = {}
    body = json.dumps({'id': 1, 'method': 'slim.request', 'params': ['', ['players', '0', '1000']]}).encode()
    req = urllib.request.Request('http://127.0.0.1:9000/jsonrpc.js', data=body, headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=3) as response:
            result = json.loads(response.read(1024 * 1024).decode())['result']
        players = result.get('players_loop', [])
        if len(players) == int(result['count']):
            lines = ['{};{};{};{}\n'.format(i, p['playerid'], quote(p['model'], safe=''),
                                               quote(p['name'], safe='')) for i, p in enumerate(players)]
            extra['all_lms_players.txt'] = ''.join(lines).encode()
    except (OSError, ValueError, KeyError, TypeError):
        pass  # An offline or password-protected LMS retains the existing inventory.
    bridge = root / 'var/lib/squeezeboxserver/prefs/upnpbridge.xml'
    if bridge.is_file() and not bridge.is_symlink():
        with regular(bridge) as f:
            data = f.read(4 * 1024 * 1024 + 1)
        require(len(data) <= 4 * 1024 * 1024, 'UPnP-Einstellungen zu groß')
        extra['upnpbridge.xml'] = data
    return extra


def export_backup(root, stream):
    root = Path(root)
    settings, playlists, music = layout(root)
    existing_chain(settings, root)
    music_path = '/' + music.relative_to(root).as_posix()
    points = mounts(root)
    manifest = {'version': 2, 'board': model(root), 'music_directory': music_path, 'files': {},
                'external_references': 0, 'missing_references': 0, 'missing_tracks': []}
    sizes = [0]
    with zipfile.ZipFile(stream, 'w', compression=zipfile.ZIP_DEFLATED, allowZip64=False) as archive:
        def append(name, data):
            safe_name(name)
            sizes[0] += len(data)
            require(sizes[0] <= CONTENT_LIMIT and len(manifest['files']) < FILE_LIMIT, 'Sicherung zu groß')
            archive.writestr(name, data)
            manifest['files'][name] = fingerprint(data)
            require(archive.fp.tell() <= ARCHIVE_LIMIT, 'Sicherung überschreitet das Uploadlimit')

        def read_file(p, limit):
            with regular(p) as f:
                metadata = os.fstat(f.fileno())
                require(metadata.st_nlink == 1, 'Mehrfach verknüpfte Datei kann nicht gesichert werden')
                size = metadata.st_size
                require(size <= min(limit, CONTENT_LIMIT - sizes[0]), 'Datei überschreitet Sicherungslimit')
                data = f.read(size + 1)
                require(len(data) == size, 'Datei hat sich während der Sicherung geändert')
                return data

        extra = inventory(root)
        for directory, _, filenames in os.walk(str(settings)):
            for name in sorted(filenames):
                p = Path(directory) / name
                rel = p.relative_to(settings).as_posix()
                if setting(rel) and rel not in extra:
                    append(rel, read_file(p, 8 * 1024 * 1024))
        for n in sorted(extra):
            append(n, extra[n])
        require('mpdvolplay.txt' in manifest['files'], 'Einstellungen der Playlist-Wiedergabe fehlen')
        for p in list_files(playlists):
            data = read_file(p, 4 * 1024 * 1024)
            append(LISTS + p.name, data)
            for ref, external in local_refs(data, music_path):
                if external:
                    manifest['external_references'] += 1
                if ref is None or MEDIA + ref in manifest['files']:
                    continue
                audio = music / ref
                if mounted(audio, music, points) or any(t.is_symlink() for t in (audio,) + tuple(audio.parents) if music in t.parents):
                    manifest['external_references'] += 1
                elif not audio.exists():
                    manifest['missing_references'] += 1
                    require(manifest['missing_references'] <= FILE_LIMIT, 'Zu viele fehlende Titel in den Playlists')
                    manifest['missing_tracks'].append({'playlist': p.name, 'path': ref})
                else:
                    require(audio.suffix.lower() in SOUND_TYPES and not any(v.startswith('.') for v in Path(ref).parts),
                            'Nicht unterstützte lokale Audiodatei')
                    append(MEDIA + ref, read_file(audio, ARCHIVE_LIMIT))
        description = json.dumps(manifest, sort_keys=True).encode()
        require(len(description) < 2 * 1024 * 1024, 'Archivmanifest zu groß')
        archive.writestr(MANIFEST, description)
    require(stream.tell() <= ARCHIVE_LIMIT, 'Sicherung überschreitet das Uploadlimit')
    return manifest


def archive_members(archive):
    entries = {}
    seen = set()
    total = 0
    require(len(archive.infolist()) <= FILE_LIMIT + 512, 'Zu viele Dateien in der Sicherung')
    for info in archive.infolist():
        name = info.orig_filename
        if name == './':
            continue
        if name.startswith('./'):
            name = name[2:]
        directory = name.endswith('/')
        if directory:
            name = name[:-1]
        safe_name(name)
        kind = stat.S_IFMT(info.external_attr >> 16)
        require(kind in (0, stat.S_IFDIR if directory else stat.S_IFREG)
                and name not in seen and not info.flag_bits & 1, 'Ungültiger oder doppelter ZIP-Eintrag')
        seen.add(name)
        if not directory:
            entries[name] = info
            total += info.file_size
    require(total <= CONTENT_LIMIT and 'mpdvolplay.txt' in entries, 'Unvollständige oder zu große Sicherung')
    return entries


def knxd_config(data, target):
    config = target.read_bytes()
    value = data.decode('ascii').strip()
    m = re.fullmatch(r'([012]);(\d{1,2})\.(\d{1,2})\.(\d{1,3})', value)
    require(m and int(m.group(2)) <= 15 and int(m.group(3)) <= 15 and int(m.group(4)) <= 255,
            'Ungültige KNX-Einstellungen')
    mode, addr = value.split(';')
    options = '-c -f9 -DTRS -b usb' if mode == '1' else '-f9 -b ip:'
    line = 'KNXD_OPTS="-e {} -E 1.1.245:5 {}"'.format(addr, options).encode()
    after, count = re.subn(br'^KNXD_OPTS=[^\r\n]*', line, config, flags=re.MULTILINE)
    require(count == 1, 'KNXD-Konfigurationszeile fehlt oder ist mehrdeutig')
    return after


def usb_rules(mapping, board):
    add = ['SUBSYSTEM!="sound", GOTO="my_usb_audio_end"', 'ACTION!="add", GOTO="my_usb_audio_end"']
    remove = ['SUBSYSTEM!="sound", GOTO="usb_audio_log_end"', 'ACTION!="remove", GOTO="usb_audio_log_end"']
    for line in mapping.decode('ascii').splitlines():
        if not line:
            continue
        m = re.fullmatch(r'(sndc(?:0[1-9]|10));(/devices/[A-Za-z0-9._:/-]+/sound/card)', line)
        require(m and '..' not in m.group(2).split('/'), 'Ungültige USB-Zuordnung')
        name, path = m.groups()
        if 'Raspberry Pi' in board:
            prefix = 'KERNEL=="card[0-9]*", DEVPATH=="{}[0-9]*"'.format(path)
        else:
            prefix = 'DEVPATH=="{}?"'.format(path)
        add.append('{}, ATTR{{id}}="{}", RUN+="/var/www/log_card.sh {} 1"'.format(prefix, name, name))
        remove.append('{}, RUN+="/var/www/log_card.sh {} 0"'.format(prefix, name))
    add.append('LABEL="my_usb_audio_end"')
    remove.append('LABEL="usb_audio_log_end"')
    return {'80-usb-audio-id.rules': ('\n'.join(add) + '\n').encode(),
            '90-usb-audio-log-remove.rules': ('\n'.join(remove) + '\n').encode()}


def plans(archive, entries, root):
    settings, playlists, music = layout(root)
    points = mounts(root)
    manifest = None
    if MANIFEST in entries:
        require(entries[MANIFEST].file_size < 2 * 1024 * 1024, 'Manifest zu groß')
        manifest = json.loads(archive.read(entries[MANIFEST]).decode('utf-8'))
        require(isinstance(manifest, dict) and manifest.get('version') == 2 and
                isinstance(manifest.get('files'), dict) and
                set(manifest['files']) == set(entries) - {MANIFEST}, 'Unvollständiges Archivmanifest')
    else:
        require(not any(n.startswith(PREFIX) for n in entries), 'Archivmanifest fehlt')
    from_board = manifest.get('board') if manifest else ''
    same_board = bool(from_board and from_board == model(root))
    requested = set()
    list_names = set()
    result = {}

    def put(path, data, role):
        require(path not in result, 'Mehrdeutiges Sicherungsziel')
        existing_chain(path, root)
        result[path] = (data, role)

    for n, info in sorted(entries.items()):
        if n == MANIFEST:
            continue
        require(info.file_size <= (ARCHIVE_LIMIT if n.startswith(MEDIA) else 8 * 1024 * 1024),
                'Eintrag überschreitet das Größenlimit')
        # Validate all members, including ignored legacy state files.
        with archive.open(info) as inp:
            h = hashlib.sha256()
            for block in iter(lambda: inp.read(65536), b''):
                h.update(block)
        if manifest:
            require(h.hexdigest() == manifest['files'][n], 'Inhalt stimmt nicht mit Sicherung überein')
        if n.startswith(LISTS):
            name = n[len(LISTS):]
            require('/' not in name and Path(name).suffix.lower() in LIST_TYPES, 'Ungültiger Playlistname')
            list_names.add(name)
            data = archive.read(info)
            source_music = manifest.get('music_directory')
            require(isinstance(source_music, str) and source_music.startswith('/'), 'Ungültiges Musikverzeichnis')
            for ref, _ in local_refs(data, source_music):
                if ref is not None:
                    requested.add(ref)
            target_music = '/' + music.relative_to(root).as_posix()
            require(target_music == source_music or not any(
                line.strip().startswith(('/', 'file:')) for line in data.decode('utf-8-sig').splitlines()),
                'Absoluter Medienpfad passt nicht zum Zielgerät')
            put(playlists / name, info, 'playlist')
        elif n.startswith(MEDIA):
            rel = n[len(MEDIA):]
            require(Path(rel).suffix.lower() in SOUND_TYPES and not any(p.startswith('.') for p in Path(rel).parts),
                    'Ungültige Audiodatei')
            target = music / rel
            require(not mounted(target, music, points), 'Audiowiederherstellung auf einem Fremdmedium abgelehnt')
            put(target, info, 'media')
        elif n.startswith(PREFIX):
            raise ValueError('Unbekannter Archivbereich')
        elif setting(n) and n not in USB:
            put(settings / n, info, 'settings')
    if manifest:
        require(all(n[len(MEDIA):] in requested for n in entries if n.startswith(MEDIA)), 'Unbenutzte Audiodatei im Archiv')
        for path in list_files(playlists):
            if path.name not in list_names:
                put(path, None, 'playlist')
    if same_board and 'mapping.txt' in entries:
        mapping = archive.read(entries['mapping.txt'])
        rules = usb_rules(mapping, from_board)
        put(settings / 'mapping.txt', mapping, 'settings')
        if 'mapping_current.txt' in entries:
            current = archive.read(entries['mapping_current.txt'])
            usb_rules(current, from_board)
            put(settings / 'mapping_current.txt', current, 'settings')
        for n, data in rules.items():
            put(settings / n, data, 'settings')
            put(root / 'etc/udev/rules.d' / n, data, 'system')
    knxd = root / 'etc/knxd.conf'
    if 'knx.txt' in entries and knxd.exists():
        existing_chain(knxd, root)
        put(knxd, knxd_config(archive.read(entries['knx.txt']), knxd), 'system')
    return result, manifest


def restore_backup(root, stream):
    root = Path(root)
    stream.seek(0, os.SEEK_END)
    require(stream.tell() <= ARCHIVE_LIMIT, 'Sicherung übersteigt 128 MiB')
    stream.seek(0)
    with zipfile.ZipFile(stream) as archive:
        plan, manifest = plans(archive, archive_members(archive), root)
        settings, playlists, music = layout(root)
        staged = {}
        previous = {}
        applied = []
        created = []
        files = []
        try:
            for target, (item, role) in sorted(plan.items(), key=lambda p: str(p[0])):
                parent = target.parent
                missing = []
                while not parent.exists():
                    missing.append(parent)
                    parent = parent.parent
                for d in reversed(missing):
                    mode = 0o775 if role == 'settings' else 0o755
                    d.mkdir(mode=mode)
                    created.append(d)
                    if hasattr(os, 'chown') and os.geteuid() == 0:
                        os.chown(str(d), d.parent.stat().st_uid, d.parent.stat().st_gid)
                    d.chmod(mode)
                existing_chain(target, root)
                old = None
                if target.exists():
                    old = target.stat()
                    require(stat.S_ISREG(old.st_mode), 'Ungültiger Ziel-Dateityp')
                if item is not None:
                    size = item.file_size if isinstance(item, zipfile.ZipInfo) else len(item)
                    require(shutil.disk_usage(str(target.parent)).free >= size + RESERVE, 'Zu wenig freier Speicher')
                    uid, gid = target.parent.stat().st_uid, target.parent.stat().st_gid
                    mode = 0o664 if role == 'settings' else 0o644
                    if old:
                        uid, gid, mode = old.st_uid, old.st_gid, old.st_mode & 0o777
                    with tempfile.NamedTemporaryFile(dir=str(target.parent), prefix='.inno-restore-', delete=False) as tmp:
                        staged[target] = tmp.name
                        files.append(tmp.name)
                        if isinstance(item, zipfile.ZipInfo):
                            with archive.open(item) as src:
                                shutil.copyfileobj(src, tmp, 65536)
                        else:
                            tmp.write(item)
                        if hasattr(os, 'fchown') and os.geteuid() == 0:
                            os.fchown(tmp.fileno(), uid, gid)
                        if hasattr(os, 'fchmod'):
                            os.fchmod(tmp.fileno(), mode)
                        tmp.flush()
                        os.fsync(tmp.fileno())
                if old:
                    with tempfile.NamedTemporaryFile(dir=str(target.parent), prefix='.inno-before-', delete=False) as tmp:
                        backup = tmp.name
                    files.append(backup)
                    os.unlink(backup)
                    os.link(str(target), backup)
                    previous[target] = backup
            for target in sorted(plan, key=str):
                existing_chain(target, root)
                prior = previous.get(target)
                require(os.path.samefile(str(target), prior) if prior else not target.exists(), 'Ziel wurde gleichzeitig geändert')
                if target in staged:
                    os.replace(staged[target], str(target))
                else:
                    os.unlink(str(target))
                applied.append(target)
        except BaseException:
            for target in reversed(applied):
                if target in previous:
                    os.replace(previous[target], str(target))
                else:
                    os.unlink(str(target))
            raise
        finally:
            for path in files:
                if os.path.lexists(path):
                    os.unlink(path)
            for d in reversed(created):
                if not any(d.iterdir()):
                    d.rmdir()
    return manifest


def main():
    import fcntl
    require(sys.argv[1:] in (['export'], ['restore']), 'Unbekannter Sicherungsbefehl')
    os.umask(0o077)
    with os.fdopen(os.open('/run/lock/innotune-settings-backup.lock', os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600), 'r+b') as lock:
        require(os.fstat(lock.fileno()).st_uid == 0 and stat.S_ISREG(os.fstat(lock.fileno()).st_mode), 'Ungültige Sperrdatei')
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if sys.argv[1] == 'export':
            # The PHP endpoint provides a private seekable file on stdout.
            if sys.stdout.buffer.seekable():
                return export_backup(Path('/'), sys.stdout.buffer)
            with tempfile.TemporaryFile() as staging:
                export_backup(Path('/'), staging)
                staging.seek(0)
                shutil.copyfileobj(staging, sys.stdout.buffer)
        else:
            if sys.stdin.buffer.seekable():
                manifest = restore_backup(Path('/'), sys.stdin.buffer)
            else:
                with tempfile.TemporaryFile() as staging:
                    for data in iter(lambda: sys.stdin.buffer.read(65536), b''):
                        require(staging.tell() + len(data) <= ARCHIVE_LIMIT, 'Sicherung übersteigt 128 MiB')
                        staging.write(data)
                    staging.seek(0)
                    manifest = restore_backup(Path('/'), staging)
            if manifest:
                try:
                    subprocess.run(['/usr/bin/mpc', 'update'], stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL, timeout=5)
                except (OSError, subprocess.TimeoutExpired):
                    pass  # The files are already committed; MPD may be disabled.


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, UnicodeError, KeyError, RuntimeError, zipfile.BadZipFile, zlib.error) as error:
        print('InnoTune-Sicherung: {}'.format(error), file=sys.stderr)
        sys.exit(1)
