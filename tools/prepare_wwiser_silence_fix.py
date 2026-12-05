"""Create a pinned local wwiser copy with its silence-duration dispatch fixed."""
from pathlib import Path
import hashlib
import json
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'work/tools/wwiser-v20260808/wwiser.pyz'
DEST = ROOT / 'work/tools/wwiser-v20260808-silencefix/wwiser.pyz'


def main():
    assert hashlib.sha256(SOURCE.read_bytes()).hexdigest().upper() == 'F4BA1368895ADAB285F27FA37B142E5DA805BCC6FB77E8DABA282DAC65D89411'
    DEST.parent.mkdir(exist_ok=True)
    if DEST.exists():
        raise FileExistsError('Preserving existing patched tool')
    member = 'wwiser/generator/render/bnode_source.py'
    with zipfile.ZipFile(SOURCE) as original, zipfile.ZipFile(DEST, 'w') as patched:
        for info in original.infolist():
            data = original.read(info.filename)
            if info.filename == member:
                old = b'if self.plugin_id == _PLUGIN_SILENCE:'
                assert data.count(old) == 1
                data = data.replace(old, b'if self.plugin_id in _PLUGIN_SILENCE:')
            patched.writestr(info, data)
    with zipfile.ZipFile(DEST) as patched:
        assert patched.testzip() is None
    report = {'original': str(SOURCE.relative_to(ROOT)), 'originalSha256': hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
              'patched': str(DEST.relative_to(ROOT)), 'patchedSha256': hashlib.sha256(DEST.read_bytes()).hexdigest(),
              'member': member, 'fix': 'plugin ID integer must use membership in the silence ID set; equality with a set always fails.',
              'upstreamVersion': 'v20260808', 'originalPreserved': True}
    (DEST.parent / 'PATCH.json').write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
