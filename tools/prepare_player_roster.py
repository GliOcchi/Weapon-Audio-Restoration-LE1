"""Prepare the Full player roster and extract source banks in a restartable batch."""
from pathlib import Path
import hashlib
import json
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'work/player-full'
INSPECTOR = ROOT / 'tools/Inspector/bin/Debug/net8.0/Inspector.dll'
CATEGORIES = ('Assault_Rifle', 'Pistol', 'Shotgun', 'Sniper_Rifle')


def run(*args):
    result = subprocess.run(['dotnet', str(INSPECTOR), *map(str, args)], capture_output=True, text=True, check=True)
    return result.stdout


def main():
    OUT.mkdir(exist_ok=True)
    mapping = json.loads((ROOT / 'work/reports/weapon-mapping.json').read_text())
    variants = [v for v in mapping['variants'] if v['category'] in CATEGORIES and 'GTH_HOP' not in v['model']]
    meshes = {v['model'] for v in variants}
    jobs, retained = [], []
    progress = OUT / 'roster-progress.json'
    prior = {j['id']: j for j in json.loads(progress.read_text())} if progress.exists() else {}
    for model in mapping['models']:
        if model['fullMesh'] not in meshes:
            continue
        source = model['primarySource']
        if not source:
            retained.append({'model': model['fullMesh'], 'reason': 'No authentic counterpart established; retain existing audio',
                             'variants': [v['variant'] for v in variants if v['model'] == model['fullMesh']]})
            continue
        events = [e for e in model['firingEvents'] if e['property'] == 'PlayerFireSound']
        assert len(events) == 1, model['fullMesh']
        event = events[0]['resolved']
        slug = re.sub(r'[^a-z0-9]+', '_', model['fullMesh'].rsplit('.', 1)[-1].lower())
        folder = OUT / 'sources' / slug
        folder.mkdir(parents=True, exist_ok=True)
        source_path = Path(source['file'])
        before = hashlib.sha256(source_path.read_bytes()).hexdigest()
        if slug in prior and prior[slug]['sourcePackageSha256'] == before:
            jobs.append(prior[slug])
            continue
        if not (folder / 'banks.json').exists():
            run('banks', source_path, folder, event.split('.')[0])
        banks = json.loads((folder / 'banks.json').read_text())
        bank_owner = source_path
        if not banks:
            game_root = next(p for p in source_path.parents if p.name.upper() in ('ME2', 'ME3'))
            bank_owner = Path(run('bankowner', source_path, event, game_root).split('BANK_OWNER=')[1].strip())
            run('banks', bank_owner, folder, event.split('.')[0])
            banks = json.loads((folder / 'banks.json').read_text())
        assert len(banks) == 1, (slug, len(banks))
        event_id = int(run('eventid', source_path, event).split('EVENT_ID=')[1].strip())
        assert any(h['Type'] == 'Event' and int(h['ID']) == event_id for h in banks[0]['hirc']), (slug, event_id)
        assert before == hashlib.sha256(source_path.read_bytes()).hexdigest()
        jobs.append({'id': slug, 'bank': 'warp_' + slug.removeprefix('wpn_').removesuffix('_mdl').removesuffix('_1a'),
                     'mesh': model['fullMesh'], 'sourcePackage': str(source_path), 'sourcePackageSha256': before,
                     'bankOwnerPackage': str(bank_owner), 'sourceMesh': source['mesh'], 'identityEvidence': model['identityStatus'],
                     'event': event, 'eventId': event_id, 'bankPath': banks[0]['path'] + '.bnk',
                     'sourceFolder': str(folder.relative_to(ROOT)), 'bankSha256': banks[0]['sha256'],
                     'categories': sorted({v['category'] for v in variants if v['model'] == model['fullMesh']})})
        (OUT / 'roster-progress.json').write_text(json.dumps(jobs, indent=2))
        print('EXTRACTED', slug, event_id, flush=True)
    assert len({j['bank'] for j in jobs}) == len(jobs)
    report = {'scope': 'AWM 2.4 Full player only; NPC deferred', 'jobs': jobs, 'retained': retained,
              'variants': [{k: v[k] for k in ('appearance', 'category', 'variant', 'model', 'le1Identities')} for v in variants]}
    (OUT / 'roster.json').write_text(json.dumps(report, indent=2))
    print('PLAYER_ROSTER_READY', len(jobs), 'sources;', len(retained), 'retained custom/unresolved models')


if __name__ == '__main__':
    main()
