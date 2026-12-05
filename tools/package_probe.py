"""Prepare the diagnostic file allowlist; final 7z packing uses ME3Tweaks' native library."""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
package = ROOT / 'work/probe-package'
baseline = json.loads((ROOT / 'work/reports/probe-script-validation.json').read_text())['baselineFunctionHashes']
(package / 'BASELINE.json').write_text(json.dumps(baseline, indent=2))
files = ['moddesc.ini', 'MergeMods/AudioRoutingProbe.m3m', 'README.md', 'VALIDATION.md', 'BASELINE.json']
actual = {path.relative_to(package).as_posix() for path in package.rglob('*') if path.is_file()}
assert actual == set(files), f'Unexpected diagnostic package contents: {actual ^ set(files)}'
assert not any(name.endswith(('.pcc', '.wem', '.bnk', '.afc', '.isb', '.asi')) for name in files)
print('Diagnostic file allowlist passed')
