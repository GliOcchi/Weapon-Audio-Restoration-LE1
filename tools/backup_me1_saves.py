"""Copy existing ME1 saves into a new project-local snapshot; never alter sources."""
import datetime
import hashlib
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
source = pathlib.Path(sys.argv[1]).resolve()
if source.name.upper() != 'ME1' or not source.is_dir():
    raise ValueError('An explicit existing ME1 save directory is required')
files = sorted(source.rglob('*.pcsav'))
if not files:
    raise ValueError('No save files found')
stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%d-%H%M%S')
destination = ROOT / 'work/save-backups' / stamp
destination.mkdir(parents=True, exist_ok=False)
entries = []
for entry in files:
    if not entry.resolve().is_relative_to(source) or entry.is_symlink():
        raise ValueError('Save path escapes the selected source directory')
    relative = entry.relative_to(source)
    data = entry.read_bytes()
    digest = hashlib.sha256(data).hexdigest().upper()
    target = destination / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open('xb') as output:
        output.write(data)
    if hashlib.sha256(target.read_bytes()).hexdigest().upper() != digest:
        raise ValueError('Backup verification failed: ' + str(relative))
    entries.append({'path': relative.as_posix(), 'bytes': len(data), 'sha256': digest})
for entry in entries:
    if hashlib.sha256((source / entry['path']).read_bytes()).hexdigest().upper() != entry['sha256']:
        raise ValueError('Source changed during capture; retain snapshot but repeat when saving is idle')
manifest = {'createdUtc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
            'source': str(source), 'backup': str(destination), 'files': entries,
            'fileCount': len(entries), 'bytes': sum(x['bytes'] for x in entries),
            'sourceFilesWritten': False, 'backupHashesVerified': True, 'sourceHashesStillMatch': True}
(destination / 'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
(ROOT / 'work/reports/persistence-save-backup.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
print(f'SAVE_BACKUP_VERIFIED: {len(entries)} files, {manifest["bytes"]} bytes, {destination}')
