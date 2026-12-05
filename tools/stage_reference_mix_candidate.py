"""Assemble the reference candidate exclusively from previously built mod banks."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

from audit_player_attack import ROOT

EARLY = ROOT / 'work/player-release-1.0-razer-dry-r1'
REVIEWED = ROOT / 'work/audio-fidelity-20261118'
TESTED = ROOT / 'work/attack-review/pistol-followup-r2'
PREVIOUS_PACKAGE = ROOT / 'work/unified-1.2-dlc-rename/mod'
INSPECTOR = ROOT / 'tools/Inspector/bin/Debug/net8.0/Inspector.dll'
RETURN_TO_10 = {
    'warp_pste': 'User prefers the 1.0 Phalanx mix over the 1.2.x tests.',
    'warp_pstb': 'Restore the pre-EQ Carnifex mix preferred before the 1.2.x changes.',
}


def by_bank(path):
    rows = json.loads(path.read_text())
    return {row['bank']: row for row in rows}


def embedded_by_bank(folder):
    return {row['path'].split(':')[0]: folder / row['filename']
            for row in json.loads((folder / 'waves.json').read_text())}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('output', type=Path)
    parser.add_argument('cue_template', type=Path)
    args = parser.parse_args()
    out = args.output.resolve()
    assert out.is_relative_to(ROOT / 'work')
    out.mkdir()
    (out / 'pairs').mkdir()
    older = by_bank(EARLY / 'rendered.json')
    reviewed = by_bank(REVIEWED / 'rendered.json')
    compared = by_bank(ROOT / 'work/attack-review/audit.json')
    tested = by_bank(TESTED / 'combined.json')
    old_embedded = embedded_by_bank(EARLY / 'embedded-audit')
    assert len(older) == 37 and older.keys() == reviewed.keys() == compared.keys() == tested.keys()
    manifest, report, changes_from_tested = [], [], []
    for bank, row in reviewed.items():
        old = older[bank]
        assert all(row[key] == old[key] for key in ('id', 'eventId', 'eventName', 'bankSha256', 'mesh'))
        use_early = bank in RETURN_TO_10
        folder, job = (EARLY, old) if use_early else (REVIEWED, row)
        pair = (folder / 'pairs' / (bank + '.bin')).read_bytes()
        if use_early:
            assert pair == old_embedded[bank].read_bytes()
        tested_pair = (TESTED / 'pairs' / (bank + '.bin')).read_bytes()
        wave = bank + ':' + row['eventName']
        if pair != tested_pair:
            changes_from_tested.append(wave)
        target = out / 'pairs' / (bank + '.bin')
        target.write_bytes(pair)
        manifest.append(job)
        report.append({
            'bank': bank, 'mesh': row['mesh'], 'event': row['event'], 'identityEvidence': row['identityEvidence'],
            'selectedMix': '1.0 dry Razer release' if use_early else '1.2 source timing and pitch review',
            'reason': RETURN_TO_10.get(bank, 'Keep verified rate/pitch handling and the reviewed per-shot timing.'),
            'attackDeltaDb1.2Minus1.0': compared[bank]['deltaDb'],
            'omittedActionsInSelectedMix': [] if use_early else row['removedLateActions'],
            'pairSha256': hashlib.sha256(pair).hexdigest(),
        })
    assert len(changes_from_tested) == 8
    (out / 'selection.json').write_text(json.dumps(report, indent=2))
    combined = out / 'rendered.json'
    combined.write_text(json.dumps(manifest, indent=2))

    def check(label, *arguments):
        run = subprocess.run(['dotnet', str(INSPECTOR), *map(str, arguments)],
                             capture_output=True, text=True)
        (out / (label + '.log')).write_text(run.stdout + run.stderr)
        run.check_returncode()
        print(label, 'OK')

    audio = out / 'WAR_PlayerAudio.pcc'
    check('build', 'playeraudio', args.cue_template.resolve(), audio, out / 'pairs', out / 'build.json', combined)
    check('diff-1.2', 'compare', REVIEWED / audio.name, audio, out / 'diff-1.2.json',
          ','.join(bank + ':' + reviewed[bank]['eventName'] for bank in RETURN_TO_10))
    check('diff-1.2.2', 'compare', TESTED / audio.name, audio, out / 'diff-1.2.2.json', ','.join(changes_from_tested))
    check('references', 'references', audio, out / 'references.json')
    embedded = out / 'embedded'
    check('embedded', 'waveaudit', audio, embedded)
    audit = embedded_by_bank(embedded)
    assert audit.keys() == reviewed.keys()
    assert all(path.read_bytes() == (out / 'pairs' / (bank + '.bin')).read_bytes()
               for bank, path in audit.items())
    dest = out / 'mod'
    shutil.copytree(PREVIOUS_PACKAGE, dest)
    shutil.copyfile(audio, dest / 'DLC_MOD_WAR/CookedPCConsole/WAR_PlayerAudio.pcc')
    desc = dest / 'moddesc.ini'
    data = desc.read_bytes()
    assert data.count(b'modver = 1.2\r\n') + data.count(b'modver = 1.2\n') == 1
    desc.write_bytes(data.replace(b'modver = 1.2', b'modver = 1.2.3'))
    for file in dest.rglob('*'):
        if file.is_file() and file.name not in ('moddesc.ini', audio.name):
            assert file.read_bytes() == (PREVIOUS_PACKAGE / file.relative_to(dest)).read_bytes()
    print(dict(Counter(row['selectedMix'] for row in report)))


if __name__ == '__main__':
    main()
