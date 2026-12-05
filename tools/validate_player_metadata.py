"""Verify every cloned model variant/VFX property and embedded audio identity."""
from pathlib import Path
import argparse
import json
import struct

from validate_authored_isact import chunks

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'work/player-full'


def normalized(p):
    d = {'name': p['name'], 'type': p['type']}
    if 'items' in p:
        d['items'] = [normalized(v) for v in p['items']]
    else:
        d['value'] = p.get('resolved', '').lower() if p['type'] == 'ObjectProperty' and p.get('value') != '0' else p.get('value')
    return d


def properties(row, exclude=()):
    return {p['name']: normalized(p) for p in row['properties'] if p['name'] not in exclude}


def prop(row, name):
    return next(p for p in row['properties'] if p['name'] == name)


def indexed(path):
    return {r['path'].lower(): r for r in json.loads(path.read_text())}


def main():
    global BASE
    parser = argparse.ArgumentParser()
    parser.add_argument('--base', type=Path, default=BASE)
    parser.add_argument('--metadata-report', type=Path, default=ROOT / 'work/reports/player-full-metadata.json')
    parser.add_argument('--routing-properties', type=Path, default=ROOT / 'work/reports/player-full-routing-properties.json')
    parser.add_argument('--report', type=Path, default=ROOT / 'work/reports/player-full-metadata-validation.json')
    options = parser.parse_args()
    BASE = options.base.resolve()
    assert BASE.is_relative_to(ROOT / 'work')
    report = json.loads(options.metadata_report.read_text())
    target = indexed(options.routing_properties)
    source_apps = indexed(ROOT / 'work/player-full/baseline/appearances.json')
    source_vfx = indexed(ROOT / 'work/player-full/baseline/vfx.json')
    source_muzzles = indexed(ROOT / 'work/player-full/baseline/muzzles.json')
    checks, coverage = [], {}
    jobs = json.loads((BASE / 'rendered.json').read_text())
    for row in report['routes']:
        source = source_apps[row['sourcePath'].lower()]
        name = row['appearance'].split('.', 1)[1]
        dest = target[name.lower()]
        assert properties(source, ('m_vfxSpecs',)) == properties(dest, ('m_vfxSpecs',)), name
        old_specs, new_specs = prop(source, 'm_vfxSpecs')['items'], prop(dest, 'm_vfxSpecs')['items']
        assert len(old_specs) == len(new_specs)
        for a, b in zip(old_specs, new_specs):
            assert [normalized(p) for p in a['items'] if p['name'] != 'm_appearance'] == [normalized(p) for p in b['items'] if p['name'] != 'm_appearance']
            old = source_vfx[prop({'properties': a['items']}, 'm_appearance')['resolved'].lower()]
            new = target[prop({'properties': b['items']}, 'm_appearance')['resolved'].lower()]
            assert properties(old, ('vfxMuzzleFlash',)) == properties(new, ('vfxMuzzleFlash',))
            old_m = source_muzzles[prop(old, 'vfxMuzzleFlash')['resolved'].lower()]
            new_m = target[prop(new, 'vfxMuzzleFlash')['resolved'].lower()]
            assert properties(old_m, ('oSoundCue',)) == properties(new_m, ('oSoundCue',))
            job = next(j for j in jobs if j['bank'] == row['bank'])
            assert prop(new_m, 'oSoundCue')['resolved'] == 'WAR_PlayerAudio.' + job['eventName']
        coverage[row['sourcePath']] = len(prop(source, 'm_variants')['items'])
        checks.append({'bank': row['bank'], 'variantPropertiesExact': True, 'vfxPropertiesExactExceptMuzzleReference': True,
                       'muzzlePropertiesExactExceptCueReference': True, 'mappedAmmoSpecs': len(old_specs)})
    wave_rows = json.loads((BASE / 'embedded-audit/waves.json').read_text())
    assert len(wave_rows) == len(jobs)
    identities = set()
    for row in wave_rows:
        bank, event = row['path'].split(':')
        assert event == 'c_' + bank + '_fire' and bank not in identities
        identities.add(bank)
        raw = (BASE / 'embedded-audit' / row['filename']).read_bytes()
        split = struct.unpack_from('<I', raw)[0]
        embedded = dict(chunks(raw[split:]))
        compiled = dict(chunks((BASE / 'compiled-v1' / (bank + '.isb')).read_bytes()))
        assert embedded[b'data'] == compiled[b'data']
        assert (bank + '.isb').encode('utf-16le') in raw
    mapped = {j['mesh'].lower() for j in jobs}
    preserved = []
    for source_path in coverage:
        for variant in prop(source_apps[source_path.lower()], 'm_variants')['items']:
            mesh = prop({'properties': variant['items']}, 'm_oModelMesh')['resolved']
            if mesh.lower() not in mapped:
                assert mesh.endswith('WPN_ASLz_MDL'), mesh
                preserved.append(mesh)
    result = {'checksPassed': True, 'models': checks, 'categoryVariantCounts': coverage,
              'currentVariantCount': sum(coverage.values()), 'retainedCustomModels': sorted(set(preserved)),
              'allEmbeddedOggExact': True, 'uniqueIdentities': len(identities), 'runtimeVerified': False}
    options.report.write_text(json.dumps(result, indent=2))
    print('PLAYER_METADATA_PROPERTY_AUDIT_OK', len(checks), 'models;', sum(coverage.values()), 'current variants;', len(identities), 'unique sounds')


if __name__ == '__main__':
    main()
