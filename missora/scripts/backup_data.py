#!/usr/bin/env python3
"""Encrypted, consistent per-database snapshots; stdlib plus gpg/optional gsutil."""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import shutil
import sqlite3
import stat
import subprocess
import tarfile
import tempfile
import time
import uuid

PROJECT = Path(__file__).resolve().parents[1]
EXCLUDED_DIRS = {'output', 'cache', 'caches', '.cache', '__pycache__', 'node_modules', '.git', '.venv'}
SQLITE_SUFFIXES = {'.db', '.sqlite', '.sqlite3'}
ARCHIVE_GLOB = 'missora-*.tar.gz.gpg'


def excluded(path):
    return (any(part in EXCLUDED_DIRS or part == '.env' or part.startswith('.env.') for part in path.parts)
            or path.name.endswith(('-wal', '-shm', '-journal', '.pyc', '.tmp'))
            or path.name.endswith('_cache.json'))


def sqlite_file(path):
    if path.suffix.lower() in SQLITE_SUFFIXES:
        return True
    with path.open('rb') as stream:
        return stream.read(16) == b'SQLite format 3\x00'


def integrity(path):
    with closing(sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)) as db:
        if db.execute('PRAGMA integrity_check').fetchall() != [('ok',)]:
            raise ValueError('Intégrité SQLite invalide.')


def snapshot_database(source, destination):
    deadline = time.monotonic() + 120
    def progress(status, remaining, total):
        if time.monotonic() > deadline:
            raise TimeoutError('Sauvegarde SQLite trop longue.')
    with closing(sqlite3.connect(source.resolve().as_uri() + '?mode=ro', uri=True, timeout=15)) as src, \
            closing(sqlite3.connect(destination)) as dst:
        src.backup(dst, pages=256, progress=progress, sleep=0.05)
        # The snapshot is a standalone database, never dependent on WAL sidecars.
        dst.execute('PRAGMA journal_mode=DELETE')
    integrity(destination)


def copy_data(source, destination):
    if not source.is_dir():
        raise ValueError('Dossier de données absent.')
    destination.mkdir(parents=True, exist_ok=True)
    for root, directories, files in os.walk(source, followlinks=False):
        base = Path(root)
        relative = base.relative_to(source)
        directories[:] = sorted(name for name in directories
                                if not (base / name).is_symlink() and not excluded(relative / name))
        for name in sorted(files):
            path = base / name
            if excluded(relative / name) or path.is_symlink() or not path.is_file():
                continue
            target = destination / relative / name
            target.parent.mkdir(parents=True, exist_ok=True)
            if sqlite_file(path):
                snapshot_database(path, target)
            else:
                shutil.copyfile(path, target)
            if target.suffix.lower() == '.json':
                json.loads(target.read_text(encoding='utf-8'))


def configuration():
    raw = os.environ.get('BACKUP_PASSPHRASE_FILE')
    if not raw:
        raise ValueError('Configure BACKUP_PASSPHRASE_FILE (fichier privé chmod 600, hors dépôt).')
    phrase = Path(raw).expanduser()
    info = phrase.lstat()
    if (not stat.S_ISREG(info.st_mode) or stat.S_IMODE(info.st_mode) != 0o600
            or info.st_uid != os.getuid() or info.st_size == 0 or phrase.resolve().is_relative_to(PROJECT)):
        raise ValueError('Le fichier de phrase de passe doit être privé, non vide, chmod 600 et hors dépôt.')
    directory = Path(os.environ.get('BACKUP_DIR') or '~/missora-backups').expanduser().resolve()
    return phrase.resolve(), directory


def run_external(command):
    # Never print external diagnostics: a tool might echo credentials or user data.
    subprocess.run(command, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def gpg_command(home, phrase):
    return ['gpg', '--homedir', str(home), '--batch', '--yes', '--pinentry-mode', 'loopback',
            '--no-autostart', '--no-symkey-cache', '--s2k-mode', '3', '--s2k-count', '65011712',
            '--passphrase-file', str(phrase)]


def backup():
    phrase, directory = configuration()
    source = Path(os.environ.get('BACKUP_DATA_DIR') or PROJECT / 'data').expanduser().resolve()
    if directory.is_relative_to(source):
        raise ValueError('BACKUP_DIR doit être hors du dossier de données.')
    templates = Path(os.environ.get('BACKUP_TEMPLATES_DIR') or PROJECT / 'templates').expanduser().resolve()
    if phrase.is_relative_to(source) or phrase.is_relative_to(templates):
        raise ValueError('La phrase de passe doit être hors des dossiers sauvegardés.')
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (directory / '.backup.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with tempfile.TemporaryDirectory(prefix='missora-backup-') as folder:
            temporary = Path(folder)
            stage = temporary / 'snapshot'
            copy_data(source, stage / 'data')
            if templates.is_dir():
                copy_data(templates, stage / 'templates')
            archive = temporary / 'snapshot.tar.gz'
            with tarfile.open(archive, 'w:gz') as tar:
                for path in sorted(stage.iterdir()):
                    tar.add(path, arcname=path.name)
            home = temporary / 'gnupg'
            home.mkdir(mode=0o700)
            name = 'missora-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ-') + uuid.uuid4().hex[:8] + '.tar.gz.gpg'
            result = directory / name
            partial = directory / ('.' + name + '.partial')
            try:
                run_external(gpg_command(home, phrase) + ['--symmetric', '--cipher-algo', 'AES256', '--output', str(partial), str(archive)])
                os.chmod(partial, 0o600)
                os.replace(partial, result)
            finally:
                partial.unlink(missing_ok=True)
        remote = os.environ.get('BACKUP_GCS_URI')
        if remote:
            if not remote.startswith('gs://'):
                raise ValueError('BACKUP_GCS_URI doit commencer par gs://.')
            run_external(['gsutil', 'cp', str(result), remote.rstrip('/') + '/' + name])
        cutoff = time.time() - 30 * 86400
        for path in directory.glob(ARCHIVE_GLOB):
            if path != result and not path.is_symlink() and path.stat().st_mtime < cutoff:
                path.unlink()
    print('Sauvegarde chiffrée créée : ' + str(result))
    return result


def unpack(archive, target):
    # Extract only regular files/directories; reject links, devices and path traversal.
    with tarfile.open(archive, 'r:gz') as tar:
        for member in tar:
            path = (target / member.name).resolve()
            if not path.is_relative_to(target.resolve()) or not (member.isdir() or member.isfile()):
                raise ValueError('Archive non sûre.')
            if member.isdir():
                path.mkdir(parents=True, exist_ok=True)
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                with tar.extractfile(member) as src, path.open('wb') as dst:
                    shutil.copyfileobj(src, dst)


def validate_snapshot(root):
    counts = {'sqlite': 0, 'json': 0}
    if not (root / 'data').is_dir():
        raise ValueError('Archive sans dossier data.')
    for path in root.rglob('*'):
        if path.is_file():
            if sqlite_file(path):
                integrity(path)
                counts['sqlite'] += 1
            if path.suffix.lower() == '.json':
                json.loads(path.read_text(encoding='utf-8'))
                counts['json'] += 1
    return counts


def restore_check():
    phrase, directory = configuration()
    archives = sorted(path for path in directory.glob(ARCHIVE_GLOB) if path.is_file() and not path.is_symlink())
    if not archives:
        raise ValueError('Aucune sauvegarde chiffrée disponible.')
    with tempfile.TemporaryDirectory(prefix='missora-restore-check-') as folder:
        temporary = Path(folder)
        home = temporary / 'gnupg'
        home.mkdir(mode=0o700)
        archive = temporary / 'snapshot.tar.gz'
        run_external(gpg_command(home, phrase) + ['--decrypt', '--output', str(archive), str(archives[-1])])
        root = temporary / 'verified'
        root.mkdir()
        unpack(archive, root)
        counts = validate_snapshot(root)
    print(f"Restauration vérifiée : {counts['sqlite']} bases SQLite, {counts['json']} JSON valides. Données en place inchangées.")
    return counts


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('backup', 'restore-check'))
    args = parser.parse_args()
    try:
        backup() if args.action == 'backup' else restore_check()
    except (OSError, ValueError, sqlite3.Error, subprocess.SubprocessError, tarfile.TarError):
        parser.exit(1, 'Échec de la sauvegarde ou du contrôle. Vérifie les chemins, permissions, données et outils.\n')
