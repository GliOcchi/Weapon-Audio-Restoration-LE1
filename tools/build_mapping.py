"""Build an evidence-linked Full-only mapping; unresolved identities remain unresolved."""
import json
import math
import pathlib
import re
from collections import Counter

ROOT = pathlib.Path(__file__).resolve().parents[1]
REPORTS = ROOT / 'work/reports'
DOCS = ROOT / 'docs'
DOCS.mkdir(exist_ok=True)

def load(name):
    return json.loads((REPORTS / name).read_text())

def leaf(path):
    return re.sub(r'(_1a|_LITE)$', '', path.rsplit('.', 1)[-1], flags=re.I).lower()

def shape(mesh):
    vertices = mesh['vertices']
    if not vertices:
        return []
    lower = [min(v[i] for v in vertices) for i in range(3)]
    upper = [max(v[i] for v in vertices) for i in range(3)]
    center = [(a + b) / 2 for a, b in zip(lower, upper)]
    diagonal = math.sqrt(sum((a - b)**2 for a, b in zip(lower, upper)))
    return [tuple((v[i] - center[i]) / diagonal for i in range(3)) for v in vertices]

sources = []
inventories = {}
for game in ('le3', 'le2'):
    inventories[game] = {row['file'].lower(): row for row in load(game + '-weapons.json')}
    for mesh in load(game + '-mesh-geometry.json'):
        mesh['game'] = game.upper()
        mesh['_shape'] = shape(mesh)
        sources.append(mesh)

full_meshes = {m['path'].lower(): m for m in load('awm-full-mesh-geometry.json')}
model_records = {}
for path, mesh in full_meshes.items():
    geom_matches = []
    normalized = shape(mesh)
    for src in sources:
        if not normalized or mesh['indices'] != src['indices'] or len(normalized) != len(src['_shape']):
            continue
        error = max(abs(x - y) for a, b in zip(normalized, src['_shape']) for x, y in zip(a, b))
        if error <= 1e-5:
            geom_matches.append({'game': src['game'], 'file': src['file'], 'mesh': src['path'], 'normalizedError': error})
    named = [s for s in sources if leaf(s['path']) == leaf(mesh['path'])]
    candidates = []
    for src in named:
        candidates.append({'game': src['game'], 'file': src['file'], 'mesh': src['path'], 'evidence': 'mesh identifier'})
    for src in geom_matches:
        if not any(x['game'] == src['game'] and x['file'] == src['file'] and x['mesh'] == src['mesh'] for x in candidates):
            candidates.append({**src, 'evidence': 'topology and normalized vertex positions'})
    # Prefer exact geometry within LE3, then an LE3 identifier supported by a geometry match.
    def rank(candidate):
        exact = any(x['game'] == candidate['game'] and x['file'] == candidate['file'] and x['mesh'] == candidate['mesh'] for x in geom_matches)
        return (candidate['game'] != 'LE3', not exact, candidate['file'], candidate['mesh'])
    candidates.sort(key=rank)
    primary = candidates[0] if candidates else None
    audio = []
    if primary:
        inv = inventories[primary['game'].lower()][primary['file'].lower()]
        owners = {x['weapon'] for x in inv.get('meshOwners', []) if x['mesh'].lower() == primary['mesh'].lower()}
        audio = [x for x in inv['firing'] if x['weapon'] in owners and x['property'] in ('PlayerFireSound', 'FireSound') and x['resolved']]
    model_records[path] = {
        'fullMesh': mesh['path'], 'geometryMatches': geom_matches, 'sourceCandidates': candidates,
        'primarySource': primary, 'firingEvents': audio,
        'identityStatus': 'geometry-supported' if geom_matches else 'identifier-only; verify before replacement' if primary else 'unresolved; preserve existing audio',
        'audioRouteStatus': 'not implemented; native firing route requires observation',
    }

engine = load('base-engine-tables.json')
appearances = {}
for table in engine:
    if table['path'].endswith('Items_ItemEffectLevels'):
        for row in table['rows']:
            c = row['cells']
            if c.get('GameEffect') == '27':
                appearances[c['Item']] = {'label': c['ItemLabel'], 'variant': int(c['Level1'])}
for row in load('awm-full-tables.json')[0]['rows']:
    c = row['cells']
    appearances[c['Item']] = {'label': c['ItemLabel'], 'variant': int(c['Level1'])}

bindings = []
weapon_source = (REPORTS / 'scripts/BioWeaponRanged.uc').read_text()
for cls, manufacturer in re.findall(r"StatsClass = Class'(\w+)', ManufacturerID = (\d+)", weapon_source):
    text = (REPORTS / ('scripts/' + cls + '.uc')).read_text()
    parent = re.search(r'extends (\w+)', text).group(1)
    category = next((name for name, marker in [('Assault_Rifle', 'AssaultRifle'), ('Sniper_Rifle', 'SniperRifle'), ('Shotgun', 'Shotgun'), ('Pistol', 'Pistol')] if marker in parent), 'unknown')
    bindings.append({'manufacturer': manufacturer, 'statsClass': cls, 'category': category})

rows = []
for appearance in load('awm-weapon-appearances.json'):
    category = appearance['path'].split('.Appearance.')[1].split('.')[0]
    for prop in appearance['properties']:
        if prop['name'] != 'm_variants':
            continue
        for variant in prop['items']:
            fields = {x['name']: x for x in variant['items']}
            model = fields.get('m_oModelMesh', {}).get('resolved')
            label = int(fields.get('m_Label', {}).get('value') or '0')
            identities = []
            if category != 'Geth':
                for manf, details in appearances.items():
                    if details['variant'] == label:
                        stats = [b['statsClass'] for b in bindings if b['manufacturer'] == manf and b['category'] == category]
                        identities.append({'manufacturerId': manf, 'label': details['label'], 'statsClasses': stats})
            record = model_records.get((model or '').lower())
            rows.append({'appearance': appearance['path'], 'category': category, 'variant': label, 'model': model,
                         'le1Identities': identities, 'mapping': record,
                         'scope': 'invisible appearance; do not replace' if 'Invis' in appearance['path'] else 'NPC/geth mapping; not in the player probe' if category == 'Geth' else 'Full player/manufacturer appearance',
                         'targetAudioReference': None, 'targetAudioStatus': 'requires in-game routing observation'})

used = {r['model'].lower() for r in rows if r['model']}
models = [model_records[x] for x in sorted(used) if x in model_records]
summary = {'appearanceVariants': len(rows), 'uniqueReferencedModels': len(used), 'identityStatus': dict(Counter(m['identityStatus'] for m in models)), 'runtimeVerified': False}
(REPORTS / 'weapon-mapping.json').write_text(json.dumps({'summary': summary, 'models': models, 'variants': rows}, indent=2))

def short_model(path):
    return path.split('.', 1)[1] if path else 'none'

lines = ['# AWM 2.4 Full weapon mapping', '', 'Generated from local package exports and tables on 2026-11-05. Lite is excluded. These are static mappings, not verified audio replacements.', '',
         f"Inventory: {len(rows)} appearance variants; {len(used)} unique referenced meshes. Machine-readable evidence: `work/reports/weapon-mapping.json`.", '',
         '## Model and audio-source evidence', '',
         'Geometry-supported means identical index buffers and vertex positions after uniform scale/translation normalization, with maximum normalized coordinate error <= 0.00001, in at least one listed LE2/LE3 source. A shared identifier alone remains provisional. Reskins can share geometry; detailed candidates and owning weapon objects are retained in the JSON. Primary sources prefer LE3. No audio is selected merely by LE1 category.', '',
         '| Full model | Primary source package | Player firing event(s) | Identity evidence |', '| --- | --- | --- | --- |']
for m in models:
    source = pathlib.Path(m['primarySource']['file']).name if m['primarySource'] else 'unresolved'
    events = sorted({a['resolved'] for a in m['firingEvents'] if a['property'] == 'PlayerFireSound'})
    if not events:
        events = sorted({a['resolved'] for a in m['firingEvents']})
    lines.append(f"| `{m['fullMesh']}` | {source} | {'; '.join('`' + e + '`' for e in events) or 'unresolved/inherited'} | {m['identityStatus']} |")
lines += ['', '## Full appearance variants and LE1 identities', '',
          'Manufacturer variants are resolved by overlaying AWM Full `Items_ItemEffectLevels_part_2` on the installed base table. LE1 identity names below come from the game\'s `StatsClassBindings`; they are internal class names, not translated UI labels. This includes extra manufacturers that lack a stats binding. Geth and invisible entries are recorded separately and are outside the initial probe.', '',
          '| Category | Variant | LE1 manufacturer / weapon identity | Model |', '| --- | --- | --- | --- |']
for row in rows:
    identities = '; '.join(x['manufacturerId'] + ': ' + (', '.join(s.removeprefix('SFXWeaponStats_') for s in x['statsClasses']) or x['label']) for x in row['le1Identities'])
    lines.append(f"| {row['category']}{' (invisible)' if 'Invis' in row['appearance'] else ''} | {row['variant']} | {identities or 'NPC/special appearance'} | `{short_model(row['model'])}` |")
lines += ['', '## Target audio and feasibility', '',
          'The target firing reference is unresolved for every row until actual firing has been observed. `BioItemWeapon.m_oSounds` and `BioAttributesItemWeapon.m_SoundSetIndex` exist, but a read-only export-table scan of all 2,662 installed base LE1 PCCs found only the empty `Default__BioWeaponSoundsSet` class default, not packaged weapon soundset instances. This does not rule out native construction or other asset-level routes.', '',
          '`BioWeaponRanged.PlayWeaponSound` and `TickFire` are native. The diagnostic observes the existing `ProxyPlaySound` event with `FireOn` as a control. Its outcome is needed before choosing a replacement method. Unknown model identities retain their existing sounds.', '',
          'The proposed two-weapon test uses manufacturer 326 Avenger (ASLa) and manufacturer 324 Crossfire (ASLd/Mattock). Their authentic LE3 player banks were extracted locally under `work/audio/`; no audio was converted to ISACT or added to an installable package.', '',
          'An internal mesh name ending `_LITE` appears in Full\'s geth-heavy appearance; this records the actual Full reference and does not add support for the Lite installation mode.', '']
(DOCS / 'WEAPON_MAPPING.md').write_text('\n'.join(lines))
print(json.dumps(summary, indent=2))
