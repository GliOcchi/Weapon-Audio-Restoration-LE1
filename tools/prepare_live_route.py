"""Insert lifecycle routing calls without changing any original statement."""
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / 'work/live-route-package/MergeMods'
OUT.mkdir(parents=True, exist_ok=True)

def function(text, name):
    match = re.search(r'^public[^\n]*\bfunction\s+(?:\w+\s+)?' + name + r'\(', text, re.M)
    if match is None:
        raise ValueError(name)
    start = text.index('{', match.start())
    depth, end = 1, start + 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[match.start():end]

targets = {
    ('BioItemEquippable', 'OnEquip'): [('        OnEquipInternal(oPawn);', '\n        Class\'WAR_LiveRouteState\'.static.RouteItem(BioItemWeaponRanged(Self), oPawn);', 'after')],
    ('BioItemEquippable', 'OnUnequip'): [('    if (None != oPawn)', '    Class\'WAR_LiveRouteState\'.static.RestoreItem(BioItemWeaponRanged(Self));\n', 'before')],
    ('BioWeaponRanged', 'FireOn'): [
        ('    if (m_bOverheated)', '    Class\'WAR_LiveRouteState\'.static.ReconcileWeapon(Self);\n', 'before'),
        ('    TickFire(0.0);', '\n    Class\'WAR_LiveRouteState\'.static.ReportWeapon(Self, "post_native_tickfire");', 'after')],
    ('BioWeaponRanged', 'FireOff'): [('    StopFireTime = WorldInfo.GameTimeSeconds;', '\n    Class\'WAR_LiveRouteState\'.static.ReportWeapon(Self, "fire_off");', 'after')],
}
changes = [
    {'entryname': name, 'assetupdate': {'assetname': 'WAR_LiveCode.pcc', 'entryname': name, 'canmergeasnew': True}}
    for name in ('WAR_LiveRouteState', 'WAR_LiveCheatManager')
]
changes.append({'entryname': 'Default__BioPlayerController', 'propertyupdates': [{'propertyname': 'CheatClass', 'propertytype': 'ObjectProperty', 'propertyvalue': 'WAR_LiveCheatManager'}]})
for (cls, name), insertions in targets.items():
    source = (ROOT / 'work/reports/lifecycle-scripts' / f'{cls}.uc').read_text(encoding='utf-8-sig')
    original = function(source, name)
    updated = original
    for anchor, inserted, position in insertions:
        if updated.count(anchor) != 1:
            raise ValueError(f'Unrecognized baseline: {cls}.{name}')
        updated = updated.replace(anchor, inserted + anchor if position == 'before' else anchor + inserted)
    restored = updated
    for _, inserted, _ in insertions:
        restored = restored.replace(inserted, '', 1)
    if restored != original:
        raise ValueError('Original statements changed')
    filename = f'{cls}.{name}.uc'
    (OUT / filename).write_text(updated + '\n', encoding='utf-8')
    changes.append({'entryname': f'{cls}.{name}', 'scriptupdate': {'scriptfilename': filename}})
(OUT / 'LiveRouteCheck.json').write_text(json.dumps({'game': 'LE1', 'files': [{'filename': 'SFXGame.pcc', 'changes': changes}]}, indent=2), encoding='utf-8')
print('Prepared four lifecycle functions; original statements preserved')
