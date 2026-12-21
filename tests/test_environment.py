"""Seed archive and deployment isolation regressions; no live database changes."""
import importlib.util
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch

START_SCRIPT = Path(__file__).parents[1] / 'deploy/backend-start.sh'

spec = importlib.util.spec_from_file_location('environment', Path(__file__).parents[1] / 'scripts/environment.py')
environment = importlib.util.module_from_spec(spec)
spec.loader.exec_module(environment)


class SeedSafetyTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        (self.root / '.runtime').mkdir()
        self.root_patch = patch.object(environment, 'ROOT', self.root)
        self.root_patch.start()

    def tearDown(self):
        self.root_patch.stop()
        self.temporary.cleanup()

    def archive_bytes(self, files=None, link=None):
        stream = io.BytesIO()
        with tarfile.open(fileobj=stream, mode='w:gz') as archive:
            for name, data in (files or {}).items():
                item = tarfile.TarInfo(name)
                item.size = len(data)
                archive.addfile(item, io.BytesIO(data))
            if link:
                item = tarfile.TarInfo('db/unsafe')
                item.type = tarfile.SYMTYPE
                item.linkname = link
                archive.addfile(item)
        return stream.getvalue()

    def unpack(self, payload):
        destination = self.root / 'unpacked'
        destination.mkdir()
        def decrypt(_args, **kwargs):
            kwargs['stdout'].write(payload)
        with patch.object(environment.subprocess, 'run', side_effect=decrypt), \
                patch.object(environment, 'community_digest', return_value='community'):
            return environment.unpack(self.root / 'seed.gpg', self.root / 'key', destination)

    def test_rejects_archive_path_traversal(self):
        with self.assertRaisesRegex(ValueError, 'Unsafe'):
            self.unpack(self.archive_bytes({'../escaped': b'private'}))
        self.assertFalse((self.root / 'escaped').exists())

    def test_rejects_archive_symlinks(self):
        with self.assertRaisesRegex(ValueError, 'Unsafe'):
            self.unpack(self.archive_bytes(link='/etc/passwd'))

    def test_rejects_modified_seed_file(self):
        manifest = {'format': 1, 'upstream': environment.PIN, 'community_sha256': 'community',
                    'files': {'database.dump': 'wrong-digest'}}
        with self.assertRaisesRegex(ValueError, 'checksums'):
            self.unpack(self.archive_bytes({'manifest.json': json.dumps(manifest).encode(),
                                            'database.dump': b'tampered'}))

    def test_rejects_different_community_source(self):
        manifest = {'format': 1, 'upstream': environment.PIN, 'community_sha256': 'different'}
        with self.assertRaisesRegex(ValueError, 'Community source'):
            self.unpack(self.archive_bytes({'manifest.json': json.dumps(manifest).encode()}))

    def test_environment_configuration_cannot_redirect_to_current_data(self):
        (self.root / '.env.production').write_text('KHETT_STATE_ROOT=.\nCOMPOSE_PROJECT_NAME=khett\n')
        with self.assertRaisesRegex(ValueError, 'state root'):
            environment.configuration('production')

    def test_init_is_private_isolated_and_preserves_existing_secrets(self):
        import os
        previous = os.umask(0o077)
        try:
            environment.init('production', None)
            environment.init('development', None)
            folder = environment.state('production')
            key = folder / '.secrets/evidence_key'
            original = key.read_bytes()
            environment.init('production', None)
            self.assertEqual(original, key.read_bytes())
            self.assertNotEqual(original, (environment.state('development') / '.secrets/evidence_key').read_bytes())
            self.assertEqual(key.stat().st_mode & 0o777, 0o600)
            self.assertEqual(environment.configuration('production')['KHETT_URL'], 'https://khett.42abudhabi.ae')
        finally:
            os.umask(previous)

    def test_existing_seed_cannot_be_replaced(self):
        environment.init('development', None)
        (environment.state('development') / 'seed.json').write_text('{}')
        with patch.object(environment, 'assert_pin'), patch.object(environment, 'run') as execute:
            with self.assertRaisesRegex(ValueError, 'already seeded'):
                environment.import_seed('development', self.root / 'seed', self.root / 'key')
            execute.assert_not_called()

    def test_unseeded_environment_cannot_start(self):
        environment.init('development', None)
        with patch.object(environment, 'assert_pin'), patch.object(environment, 'run') as execute:
            with self.assertRaisesRegex(ValueError, 'Import and verify'):
                environment.up('development', False)
            execute.assert_not_called()

    def test_seed_cannot_be_exported_into_public_source(self):
        with patch.object(environment, 'assert_pin'):
            with self.assertRaisesRegex(ValueError, 'Store seeds'):
                environment.export_seed(self.root / 'seed.gpg', self.root / 'key', None)

    def startup(self, seeded, pending=False):
        import os
        import subprocess
        commands = self.root / 'commands'
        binaries = self.root / 'bin'
        binaries.mkdir()
        for name, body in {
            'python': '#!/bin/sh\nprintf "%s\\n" "$*" >> "$STARTUP_COMMANDS"\nif [ "$3" = "--check" ]; then exit "$PENDING_MIGRATIONS"; fi\n',
            'gunicorn': '#!/bin/sh\nexit 0\n',
        }.items():
            script = binaries / name
            script.write_text(body)
            script.chmod(0o700)
        subprocess.run(['bash', str(START_SCRIPT)], check=True, env={**os.environ,
            'PATH': f'{binaries}:{os.environ["PATH"]}', 'STARTUP_COMMANDS': str(commands),
            'PENDING_MIGRATIONS': '1' if pending else '0',
            'KHETT_SKIP_BOOTSTRAP': 'true' if seeded else '', 'KHETT_SEED_DEMO': ''})
        return commands.read_text().splitlines()

    def test_seeded_startup_does_not_refresh_existing_records(self):
        self.assertEqual(self.startup(True), ['manage.py migrate --check --noinput'])

    def test_seeded_schema_upgrade_applies_migrations(self):
        self.assertEqual(self.startup(True, pending=True),
                         ['manage.py migrate --check --noinput', 'manage.py migrate --noinput'])

    def test_original_installation_still_bootstraps(self):
        self.assertEqual(self.startup(False), ['manage.py migrate --noinput',
                         'manage.py storelibraries', 'manage.py khett_bootstrap'])


if __name__ == '__main__':
    unittest.main()
