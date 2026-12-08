import io
from contextlib import closing
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import tarfile
import tempfile
import time
import unittest
from unittest.mock import patch

from scripts import backup_data


@unittest.skipUnless(shutil.which('gpg'), 'gpg absent')
class BackupTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.data = self.root / 'data'
        self.data.mkdir()
        self.phrase = self.root / 'private-passphrase'
        self.phrase.write_text('test-only-ephemeral-phrase\n')
        self.phrase.chmod(0o600)
        self.destination = self.root / 'backups'
        env = {'BACKUP_DATA_DIR': str(self.data), 'BACKUP_TEMPLATES_DIR': str(self.root / 'templates'),
               'BACKUP_DIR': str(self.destination), 'BACKUP_PASSPHRASE_FILE': str(self.phrase), 'BACKUP_GCS_URI': ''}
        patcher = patch.dict(os.environ, env)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.env = {**os.environ, **env}
        self.repo = Path(__file__).resolve().parents[1]

    def populate(self):
        for relative in ('applications.db', 'users/alice/tracker.sqlite', '.auth/sessions.sqlite', 'backups/history.db'):
            path = self.data / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            with closing(sqlite3.connect(path)) as db:
                db.execute('CREATE TABLE records (value TEXT)')
                db.execute('INSERT INTO records VALUES (?)', ('saved',))
                db.commit()
        for relative, value in (('truth.json', '{}'), ('users/alice/profile.json', '{"name":"Test"}'),
                                ('users/alice/templates/photo.png', 'photo'), ('private-file.txt', 'file'),
                                ('users/alice/.env', 'excluded'), ('output/generated.txt', 'excluded'),
                                ('users/alice/output/cv.pdf', 'excluded'), ('resolver_cache.json', '{}'),
                                ('caches/transient.json', '{}')):
            path = self.data / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(value)
        (self.data / 'linked-file').symlink_to(self.phrase)
        templates = self.root / 'templates'
        templates.mkdir()
        (templates / 'profile_photo.png').write_bytes(b'photo')
        (templates / 'config.json').write_text('{}')

    def decrypt(self, archive, folder):
        home = folder / 'gpg'
        home.mkdir(mode=0o700)
        tar = folder / 'archive.tar.gz'
        backup_data.run_external(backup_data.gpg_command(home, self.phrase) + ['--decrypt', '--output', str(tar), str(archive)])
        target = folder / 'snapshot'
        target.mkdir()
        backup_data.unpack(tar, target)
        return target

    def test_scripts_round_trip_all_databases_json_and_user_files(self):
        self.populate()
        before = {str(p): p.read_bytes() for p in self.data.rglob('*') if p.is_file() and not p.is_symlink()}
        subprocess.run([str(self.repo / 'scripts/backup.sh')], env=self.env, check=True, capture_output=True)
        archives = list(self.destination.glob(backup_data.ARCHIVE_GLOB))
        self.assertEqual(len(archives), 1)
        self.assertEqual(archives[0].stat().st_mode & 0o777, 0o600)
        subprocess.run([str(self.repo / 'scripts/restore_check.sh')], env=self.env, check=True, capture_output=True)
        with tempfile.TemporaryDirectory() as folder:
            target = self.decrypt(archives[0], Path(folder))
            self.assertEqual(backup_data.validate_snapshot(target), {'sqlite': 4, 'json': 3})
            self.assertEqual((target / 'data/users/alice/templates/photo.png').read_text(), 'photo')
            self.assertEqual((target / 'templates/profile_photo.png').read_bytes(), b'photo')
            for excluded in ('users/alice/.env', 'output/generated.txt', 'users/alice/output/cv.pdf',
                             'resolver_cache.json', 'caches/transient.json', 'linked-file'):
                self.assertFalse((target / 'data' / excluded).exists())
        self.assertEqual(before, {str(p): p.read_bytes() for p in self.data.rglob('*') if p.is_file() and not p.is_symlink()})
        self.assertFalse(list(self.destination.glob('*.tar.gz')))

    def test_wal_committed_content_is_in_snapshot(self):
        path = self.data / 'open.db'
        db = sqlite3.connect(path)
        self.addCleanup(db.close)
        db.execute('PRAGMA journal_mode=WAL')
        db.execute('PRAGMA wal_autocheckpoint=0')
        db.execute('CREATE TABLE items (value TEXT)')
        db.execute("INSERT INTO items VALUES ('committed-in-wal')")
        db.commit()
        self.assertTrue(Path(str(path) + '-wal').exists())
        db.execute("INSERT INTO items VALUES ('uncommitted')")
        archive = backup_data.backup()
        with tempfile.TemporaryDirectory() as folder:
            target = self.decrypt(archive, Path(folder))
            with closing(sqlite3.connect(target / 'data/open.db')) as restored:
                self.assertEqual(restored.execute('SELECT value FROM items').fetchone(), ('committed-in-wal',))
            self.assertFalse((target / 'data/open.db-wal').exists())

    def test_passphrase_permissions_and_location(self):
        self.phrase.chmod(0o644)
        self.assertRaises(ValueError, backup_data.configuration)
        self.phrase.chmod(0o600)
        self.phrase.write_text('')
        self.assertRaises(ValueError, backup_data.configuration)
        with patch.dict(os.environ, BACKUP_PASSPHRASE_FILE=str(self.repo / 'AGENTS.md')):
            self.assertRaises(ValueError, backup_data.configuration)

    def test_retention_and_optional_cloud_copy(self):
        self.populate()
        self.destination.mkdir()
        old = self.destination / 'missora-20000101T000000Z-old.tar.gz.gpg'
        fresh = self.destination / 'missora-20000102T000000Z-fresh.tar.gz.gpg'
        unrelated = self.destination / 'keep.txt'
        for path in (old, fresh, unrelated):
            path.write_text('fixture')
        os.utime(old, (time.time() - 31 * 86400,) * 2)
        original = backup_data.run_external
        def run(command):
            if command[0] != 'gsutil':
                original(command)
        with patch.dict(os.environ, BACKUP_GCS_URI='gs://example-test/backups'), patch.object(backup_data, 'run_external', side_effect=run) as external:
            archive = backup_data.backup()
        self.assertFalse(old.exists())
        self.assertTrue(fresh.exists())
        self.assertTrue(unrelated.exists())
        self.assertEqual(external.call_args.args[0], ['gsutil', 'cp', str(archive), 'gs://example-test/backups/' + archive.name])

    def test_failed_encryption_leaves_no_partial_or_plain_archive(self):
        self.populate()
        with patch.object(backup_data, 'run_external', side_effect=subprocess.CalledProcessError(1, 'gpg')):
            self.assertRaises(subprocess.CalledProcessError, backup_data.backup)
        self.assertEqual([p.name for p in self.destination.iterdir()], ['.backup.lock'])

    def test_invalid_json_or_sqlite_is_rejected(self):
        (self.data / 'bad.json').write_text('{')
        self.assertRaises(ValueError, backup_data.backup)
        (self.data / 'bad.json').unlink()
        (self.data / 'broken.db').write_text('not a database')
        self.assertRaises(sqlite3.DatabaseError, backup_data.backup)
        self.assertRaises((ValueError, sqlite3.DatabaseError), backup_data.validate_snapshot, self.root)

    def test_restore_rejects_bad_json_and_corrupt_ciphertext(self):
        self.populate()
        archive = backup_data.backup()
        with patch.object(backup_data, 'unpack', side_effect=lambda tar, target: ((target / 'data').mkdir(), (target / 'data/bad.json').write_text('{'))):
            self.assertRaises(ValueError, backup_data.restore_check)
        archive.write_bytes(b'corrupted ciphertext')
        self.assertRaises(subprocess.CalledProcessError, backup_data.restore_check)

    def test_archive_path_traversal_and_links_are_rejected(self):
        for name, link in (('../escape', False), ('data/link', True)):
            with self.subTest(name=name):
                archive = self.root / 'hostile.tar.gz'
                with tarfile.open(archive, 'w:gz') as tar:
                    member = tarfile.TarInfo(name)
                    if link:
                        member.type = tarfile.SYMTYPE
                        member.linkname = '/etc/passwd'
                        tar.addfile(member)
                    else:
                        member.size = 1
                        tar.addfile(member, io.BytesIO(b'x'))
                self.assertRaises(ValueError, backup_data.unpack, archive, self.root / 'check')
