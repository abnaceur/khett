#!/usr/bin/env python3
"""Isolated deployments seeded with a verified, encrypted copy of the current data.

No document bodies, SQL rows, passwords or account credentials are printed.
Requires Python 3.12+, Docker Compose and GnuPG. Run --help for commands.
"""
import argparse
import base64
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import tarfile
import tempfile
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
PIN = 'af1eee4f2a7fb2e3cc8b44532eda6cd1194ed550'
ENVIRONMENTS = ('development', 'production')
WRITERS = ('proxy', 'frontend', 'worker', 'huey', 'backend', 'analyzer', 'codex', 'qdrant')


def run(args, **kwargs):
    return subprocess.run(args, check=True, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, **kwargs).stdout


def configuration(name):
    path = ROOT / f'.env.{name}'
    if not path.is_file():
        raise ValueError(f'Run init {name} first.')
    values = dict(line.split('=', 1) for line in path.read_text().splitlines()
                  if line and not line.startswith('#'))
    # Fixed isolated destinations: never redirect an import into the current setup.
    expected = f'.runtime/environments/{name}'
    if values.get('KHETT_STATE_ROOT') != expected:
        raise ValueError('Unexpected state root; refusing to operate.')
    if values.get('COMPOSE_PROJECT_NAME') != f'khett-{name}':
        raise ValueError('Unexpected Compose project; refusing to operate.')
    return values


def compose(name=None):
    if name is None:
        return ['docker', 'compose', '--env-file', '.env', '-p', 'khett', '-f', 'compose.yaml']
    configuration(name)
    return ['docker', 'compose', '--env-file', f'.env.{name}', '-p', f'khett-{name}',
            '-f', 'compose.yaml', '-f', f'compose.{name}.yaml']


def state(name):
    return ROOT / configuration(name)['KHETT_STATE_ROOT']


def sql(command, statement):
    return run(command + ['exec', '-T', 'postgres', 'psql', '-X', '-v', 'ON_ERROR_STOP=1',
                          '-U', 'khett', '-d', 'khett', '-Atc', statement]).decode().strip()


def database_state(command):
    tables = json.loads(sql(command, "SELECT coalesce(json_agg(json_build_array(schemaname,tablename) ORDER BY schemaname,tablename),'[]') FROM pg_tables WHERE schemaname NOT IN ('pg_catalog','information_schema') AND schemaname NOT LIKE 'pg_toast%';"))
    statements = []
    for schema, table in tables:
        identifier = '.'.join('"' + s.replace('"', '""') + '"' for s in (schema, table))
        label = (schema + '.' + table).replace("'", "''")
        statements.append(f"SELECT json_build_object('table','{label}','rows',count(*),'digest',md5(coalesce(string_agg(h,'' ORDER BY h),'')))::text FROM (SELECT md5(row_to_json(t)::text) h FROM {identifier} t) s")
    result = [json.loads(row) for row in sql(command, ' UNION ALL '.join(statements)).splitlines()] if statements else []
    sequences = json.loads(sql(command, "SELECT coalesce(json_agg(row_to_json(s) ORDER BY schemaname,sequencename),'[]') FROM pg_sequences s WHERE schemaname NOT IN ('pg_catalog','information_schema');"))
    return {'tables': sorted(result, key=lambda item: item['table']), 'sequences': sequences}


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def inventory(folder):
    entries = {}
    for path in sorted(folder.rglob('*')):
        if path.is_symlink():
            raise ValueError('Seed storage must not contain symbolic links.')
        if path.is_file() and path != folder / 'manifest.json':
            entries[path.relative_to(folder).as_posix()] = digest(path)
    return entries


def assert_pin():
    # Source downloads and workspace snapshots can omit submodule Git metadata.
    # Check it when available; the seed additionally binds the actual community tree.
    if f'Commit: {PIN}' not in (ROOT / 'docs/UPSTREAM.md').read_text():
        raise ValueError('Upstream does not match the required community pin.')
    result = subprocess.run(['git', '-C', 'upstream', 'rev-parse', 'HEAD'],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if result.returncode == 0 and result.stdout.decode().strip() != PIN:
        raise ValueError('Upstream does not match the required community pin.')


def community_digest():
    checksum = hashlib.sha256()
    ignored = {'.git', 'enterprise', 'node_modules', '.venv', '__pycache__', '.pytest_cache', 'test-results'}
    for directory, directories, files in os.walk(ROOT / 'upstream'):
        directories[:] = sorted(name for name in directories if name not in ignored)
        for name in sorted(files):
            if name in ignored:
                continue
            path = Path(directory) / name
            relative = path.relative_to(ROOT / 'upstream').as_posix()
            checksum.update(relative.encode() + b'\0' + digest(path).encode() + b'\0')
    return checksum.hexdigest()


def init(name, url):
    if (ROOT / f'.env.{name}').exists():
        configuration(name)
        print(f'{name}: existing configuration preserved.')
        return
    url = url or ('https://khett.42abudhabi.ae' if name == 'production' else 'https://localhost:9443')
    parsed = urlsplit(url)
    if (parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password
            or parsed.path or parsed.query or parsed.fragment
            or any(ch.isspace() for ch in url) or any(ch in url for ch in "$'\"#\\")):
        raise ValueError('Use an HTTPS origin without credentials, path or query.')
    if name == 'development' and url != 'https://localhost:9443':
        raise ValueError('Development uses https://localhost:9443.')
    if name == 'production' and parsed.port not in (None, 443):
        raise ValueError('Production publishes standard HTTPS port 443.')
    relative = f'.runtime/environments/{name}'
    folder = ROOT / relative
    secret_dir = folder / '.secrets'
    secret_dir.mkdir(parents=True, mode=0o700, exist_ok=True)
    values = {'django_key': secrets.token_urlsafe(64), 'postgres_password': secrets.token_urlsafe(40),
              'admin_password': secrets.token_urlsafe(32), 'backup_key': secrets.token_urlsafe(64),
              'service_token': secrets.token_urlsafe(48),
              'evidence_key': base64.urlsafe_b64encode(secrets.token_bytes(32)).decode()}
    for key, value in values.items():
        if not (secret_dir / key).exists():
            (secret_dir / key).write_text(value + '\n')
    for directory in ('db', 'codex', 'source'):
        (folder / '.runtime' / directory).mkdir(parents=True, exist_ok=True, mode=0o700)
    subnet = '10.248.43.0/24' if name == 'production' else '10.248.44.0/24'
    (ROOT / f'.env.{name}').write_text(
        f'COMPOSE_PROJECT_NAME=khett-{name}\nKHETT_STATE_ROOT={relative}\n'
        f'KHETT_UID={os.getuid()}\nKHETT_GID={os.getgid()}\nKHETT_URL={url}\n'
        f'KHETT_ALLOWED_HOSTS=backend,localhost,127.0.0.1,{parsed.hostname}\n'
        f'KHETT_SUBNET={subnet}\nKHETT_SEED_DEMO=\nKHETT_SKIP_BOOTSTRAP=true\n')
    print(f'{name}: private configuration created; import a seed before startup.')


def export_seed(archive, key, source):
    assert_pin()
    if archive.is_relative_to(ROOT) and archive.relative_to(ROOT).parts[0] not in ('backups', '.runtime'):
        raise ValueError('Store seeds under backups/ or .runtime/, or outside the repository.')
    if archive.exists():
        raise ValueError('Refusing to overwrite an existing seed.')
    if not key.is_file():
        raise ValueError('Backup key file is missing.')
    command = compose(source)
    source_root = state(source) if source else ROOT
    running = run(command + ['ps', '--services', '--status', 'running']).decode().split()
    if 'postgres' not in running:
        raise ValueError('Source PostgreSQL must be running.')
    paused = [service for service in WRITERS if service in running]
    archive.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='seed-export-', dir=ROOT / '.runtime') as temporary:
        folder = Path(temporary)
        try:
            # Stop ingress, queues, analysis and index writes for a consistent snapshot.
            if paused:
                run(command + ['stop', *paused])
            before = database_state(command)
            if not before['tables']:
                raise ValueError('Source database is empty.')
            with (folder / 'database.dump').open('wb') as stream:
                subprocess.run(command + ['exec', '-T', 'postgres', 'pg_dump', '-U', 'khett',
                                           '-d', 'khett', '--format=custom'], stdout=stream,
                               stderr=subprocess.PIPE, check=True)
            shutil.copytree(source_root / '.runtime/db', folder / 'db')
            (folder / 'keys').mkdir()
            for name in ('django_key', 'evidence_key'):
                shutil.copyfile(source_root / '.secrets' / name, folder / 'keys' / name)
            run(command + ['cp', 'qdrant:/qdrant/storage', str(folder / 'qdrant')])
            if database_state(command) != before:
                raise ValueError('Database changed during export; retry with all writers stopped.')
            manifest = {'format': 1, 'created_at': datetime.now(timezone.utc).isoformat(),
                        'upstream': PIN, 'community_sha256': community_digest(),
                        'database': before, 'files': inventory(folder),
                        'excluded': ['managed Codex account credentials', 'host Codex credentials',
                                     'TLS certificates', 'database and internal service passwords']}
            (folder / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
        finally:
            if paused:
                run(command + ['start', *paused])
        # Encryption runs after the source resumes. Plaintext staging is private and temporary.
        with tempfile.TemporaryFile(dir=ROOT / '.runtime') as stream:
            with tarfile.open(fileobj=stream, mode='w:gz') as tar:
                for entry in sorted(folder.iterdir()):
                    tar.add(entry, arcname=entry.name)
            stream.seek(0)
            try:
                run(['gpg', '--batch', '--pinentry-mode', 'loopback', '--passphrase-file', str(key),
                     '--symmetric', '--cipher-algo', 'AES256', '--output', str(archive)], stdin=stream)
            except BaseException:
                archive.unlink(missing_ok=True)
                raise
    print(f'Encrypted seed: {archive.relative_to(ROOT) if archive.is_relative_to(ROOT) else archive}')
    print(f'Verified source: {len(before["tables"])} tables; {sum(t["rows"] for t in before["tables"])} rows.')


def unpack(archive, key, folder):
    with tempfile.TemporaryFile(dir=ROOT / '.runtime') as stream:
        subprocess.run(['gpg', '--batch', '--pinentry-mode', 'loopback', '--passphrase-file', str(key),
                        '--decrypt', str(archive)], stdout=stream, stderr=subprocess.PIPE, check=True)
        stream.seek(0)
        with tarfile.open(fileobj=stream, mode='r:gz') as tar:
            members = tar.getmembers()
            names = set()
            for member in members:
                path = Path(member.name)
                if (path.is_absolute() or '..' in path.parts or member.name in names
                        or not (member.isfile() or member.isdir())):
                    raise ValueError('Unsafe seed archive member.')
                names.add(member.name)
            tar.extractall(folder, members=members, filter='data')
    manifest = json.loads((folder / 'manifest.json').read_text())
    if manifest['format'] != 1 or manifest['upstream'] != PIN:
        raise ValueError('Unsupported seed format or upstream pin.')
    if manifest['community_sha256'] != community_digest():
        raise ValueError('Community source differs from the seed source.')
    if inventory(folder) != manifest['files']:
        raise ValueError('Seed file checksums do not match.')
    for required in ('database.dump', 'keys/django_key', 'keys/evidence_key'):
        if required not in manifest['files']:
            raise ValueError('Seed is missing required data.')
    if not (folder / 'db').is_dir() or not (folder / 'qdrant').is_dir():
        raise ValueError('Seed storage is incomplete.')
    return manifest


def import_seed(name, archive, key):
    assert_pin()
    target = state(name)
    marker = target / 'seed.json'
    if marker.exists():
        raise ValueError('Environment is already seeded; existing data will not be overwritten.')
    command = compose(name)
    services = run(command + ['ps', '--services', '--status', 'running']).decode().split()
    if any(service != 'postgres' for service in services):
        raise ValueError('Destination application services must be stopped before seeding.')
    for directory in ('db', 'codex'):
        if any((target / '.runtime' / directory).iterdir()):
            raise ValueError(f'Destination {directory} storage is not empty.')
    with tempfile.TemporaryDirectory(prefix='seed-import-', dir=ROOT / '.runtime') as temporary:
        folder = Path(temporary)
        manifest = unpack(archive, key, folder)
        run(command + ['up', '-d', '--wait', 'postgres'])
        if database_state(command)['tables']:
            raise ValueError('Destination database is not empty; refusing to replace data.')
        # This offline helper is the same pinned Qdrant image with its entrypoint replaced.
        # Check its volume before any restore; never overwrite an existing index.
        run(command + ['run', '--rm', '--no-deps', '--entrypoint', 'sh', 'qdrant', '-ec',
                       'test -z "$(ls -A /qdrant/storage)"'])
        with (folder / 'database.dump').open('rb') as stream:
            run(command + ['exec', '-T', 'postgres', 'pg_restore', '-U', 'khett', '-d', 'khett',
                           '--no-owner', '--exit-on-error', '--single-transaction'], stdin=stream)
        if database_state(command) != manifest['database']:
            raise ValueError('Restored database differs from the seed. Environment left stopped.')
        shutil.copytree(folder / 'db', target / '.runtime/db', dirs_exist_ok=True)
        for key_name in ('django_key', 'evidence_key'):
            shutil.copyfile(folder / 'keys' / key_name, target / '.secrets' / key_name)
        with tempfile.TemporaryFile(dir=ROOT / '.runtime') as stream:
            with tarfile.open(fileobj=stream, mode='w') as tar:
                for entry in sorted((folder / 'qdrant').iterdir()):
                    tar.add(entry, arcname=entry.name)
            stream.seek(0)
            run(command + ['run', '--rm', '-T', '--no-deps', '--entrypoint', 'sh', 'qdrant',
                           '-ec', 'tar -xf - -C /qdrant/storage'], stdin=stream)
        # Read back restored files, including the offline Qdrant volume.
        verification = folder / 'verification'
        verification.mkdir()
        run(command + ['create', 'qdrant'])
        run(command + ['cp', 'qdrant:/qdrant/storage', str(verification / 'qdrant')])
        for path, checksum in manifest['files'].items():
            if path.startswith('db/'):
                restored = target / '.runtime' / path
            elif path.startswith('qdrant/'):
                restored = verification / path
            elif path.startswith('keys/'):
                restored = target / '.secrets' / Path(path).name
            else:
                continue
            if digest(restored) != checksum:
                raise ValueError('Restored storage differs from seed. Environment left stopped.')
        marker.write_text(json.dumps({'seed_sha256': digest(archive), 'manifest': manifest}, indent=2) + '\n')
    print(f'{name}: all database tables, sequences, documents and index files verified against seed.')
    print('Existing passwords/MFA retained. Reconnect Codex separately in this environment.')


def up(name, build):
    assert_pin()
    folder = state(name)
    if not (folder / 'seed.json').is_file():
        raise ValueError('Import and verify a seed before startup.')
    run(['bash', 'scripts/package-source.sh'], env={**os.environ, 'KHETT_STATE_ROOT': str(folder)})
    command = compose(name) + ['up', '-d', '--wait', '--wait-timeout', '1200']
    if build:
        command.append('--build')
    subprocess.run(command, check=True)
    print(f'{name} is running at {configuration(name)["KHETT_URL"]}')


def main():
    os.chdir(ROOT)
    os.umask(0o077)
    # Shell overrides must not redirect an explicitly selected environment to another one.
    for key in list(os.environ):
        if key.startswith(('KHETT_', 'COMPOSE_')):
            os.environ.pop(key)
    (ROOT / '.runtime').mkdir(exist_ok=True, mode=0o700)
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    initialize = commands.add_parser('init')
    initialize.add_argument('environment', choices=ENVIRONMENTS)
    initialize.add_argument('--url')
    export = commands.add_parser('export')
    export.add_argument('archive', type=Path)
    export.add_argument('--key-file', type=Path, default=ROOT / '.secrets/backup_key')
    export.add_argument('--source', choices=ENVIRONMENTS, help='Default: current local setup')
    seed = commands.add_parser('seed')
    seed.add_argument('environment', choices=ENVIRONMENTS)
    seed.add_argument('archive', type=Path)
    seed.add_argument('--key-file', type=Path, required=True)
    start = commands.add_parser('up')
    start.add_argument('environment', choices=ENVIRONMENTS)
    start.add_argument('--build', action='store_true')
    passthrough = commands.add_parser('compose', help='Run Compose against an isolated environment')
    passthrough.add_argument('environment', choices=ENVIRONMENTS)
    passthrough.add_argument('arguments', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    try:
        if args.command == 'init':
            init(args.environment, args.url)
        elif args.command == 'export':
            export_seed(args.archive.resolve(), args.key_file.resolve(), args.source)
        elif args.command == 'seed':
            import_seed(args.environment, args.archive.resolve(), args.key_file.resolve())
        elif args.command == 'up':
            up(args.environment, args.build)
        else:
            subprocess.run(compose(args.environment) + args.arguments, check=True)
    except (ValueError, OSError, KeyError, tarfile.TarError, subprocess.CalledProcessError) as error:
        if isinstance(error, subprocess.CalledProcessError):
            # Subprocess diagnostics can contain SQL rows or private filenames.
            print(f'Operation failed ({error.cmd[0]}, exit {error.returncode}); private subprocess output suppressed.', file=sys.stderr)
        else:
            print(str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
