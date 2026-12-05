"""Read-only game preflight for the built Full player package."""
from pathlib import Path
import argparse
import hashlib
import json
import subprocess

from validate_player_metadata import normalized

ROOT = Path(__file__).resolve().parents[1]
INSPECTOR = ROOT / 'tools/Inspector/bin/Debug/net8.0/Inspector.dll'
BASE = ROOT / 'work/player-full/baseline'


def inspect(*args, allow_mismatch=False):
    result = subprocess.run(['dotnet', str(INSPECTOR), *map(str, args)], capture_output=True, text=True)
    if result.returncode and not allow_mismatch:
        raise RuntimeError(result.stderr or result.stdout)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--game-root', type=Path, default=Path(r'E:\Programas\Steam\steamapps\common\Mass Effect Legendary Edition\Game\ME1'))
    parser.add_argument('--report-tag', default='player-full')
    args = parser.parse_args()
    cooked = args.game_root / 'BioGame/CookedPCConsole'
    reports = ROOT / 'work/reports'
    assert args.report_tag.replace('-', '').replace('.', '').isalnum()
    tag = args.report_tag
    full = args.game_root / 'BioGame/DLC/DLC_MOD_AdvancedWeaponModels/CookedPCConsole/BIOG_2DA_Weapon_Equipment_X.pcc'
    reference = ROOT / 'work/inputs/AWM/Full_Mode/CookedPCConsole/BIOG_2DA_Weapon_Equipment_X.pcc'
    assert full.exists() and full.read_bytes() == reference.read_bytes(), 'AWM 2.4 Full table differs or is missing; inspect before installing.'
    current = reports / (tag + '-preflight-appearances.json')
    inspect('dump', cooked / 'BIOC_Materials.pcc', current, 'BioAppearanceItemWeapon')
    actual = {r['path']: r for r in json.loads(current.read_text())}
    expected = {r['path']: r for r in json.loads((BASE / 'appearances.json').read_text())}
    appearance_sets = {'personal16': expected}
    standard_path = ROOT / 'work/bugreport-20261108/stock-appearances.json'
    if standard_path.exists():
        appearance_sets['standard15'] = {r['path']: r for r in json.loads(standard_path.read_text())}
    selected_appearances = {}
    used = {r['sourcePath'] for r in json.loads((reports / 'player-full-metadata.json').read_text())['routes']}
    for name in used:
        assert name in actual
        selected_appearances[name] = next((label for label, rows in appearance_sets.items() if name in rows and
                                          [normalized(p) for p in actual[name]['properties']] ==
                                          [normalized(p) for p in rows[name]['properties']]), None)
        assert selected_appearances[name] is not None, 'Appearance differs from both verified Full profiles: ' + name
    stock_path = ROOT / 'src/live-route/BASELINE.json'
    stock = json.loads(stock_path.read_text())
    legacy_report = BASE / 'legacy-script-hashes.json'
    inspect('checkbaseline', ROOT / 'work/audio-proof-fixture-0.4.0/BioGame/CookedPCConsole/SFXGame.pcc', stock_path, legacy_report, allow_mismatch=True)
    assert legacy_report.exists()
    legacy = json.loads(legacy_report.read_text())['actual']
    profiles = {'stock': stock, 'private 0.4': legacy}
    compat = ROOT / 'work/full-compat-20261108'
    for label in ('stock', 'personal', 'upgrade', 'dao'):
        fixture = compat / ('fixture-' + label) / 'BioGame/CookedPCConsole/SFXGame.pcc'
        if fixture.exists():
            profile_report = BASE / ('full-compat-' + label + '-hashes.json')
            inspect('checkbaseline', fixture, stock_path, profile_report, allow_mismatch=True)
            profiles['Full compatibility ' + label] = json.loads(profile_report.read_text())['actual']
    for label in ('clean', 'upgrade'):
        profile_report = BASE / ('player-1.0-' + label + '-hashes.json')
        inspect('checkbaseline', ROOT / 'work/player-full' / ('fixture-' + label) / 'BioGame/CookedPCConsole/SFXGame.pcc', stock_path, profile_report, allow_mismatch=True)
        profiles['player 1.0 ' + label] = json.loads(profile_report.read_text())['actual']
    # These profiles were generated and boundary/reference-checked by the
    # native 1.1 merge fixtures. Existing player updates can have different
    # object indexes from a clean import, so retain their exact hashes too.
    for label in ('clean', 'upgrade-proof', 'upgrade-player'):
        fixture = ROOT / 'work/player-audio-revision-1.1.0' / ('fixture-' + label) / 'BioGame/CookedPCConsole/SFXGame.pcc'
        if not fixture.exists():
            continue
        profile_report = BASE / ('player-1.1-' + label + '-hashes.json')
        inspect('checkbaseline', fixture, stock_path, profile_report, allow_mismatch=True)
        profiles['player 1.1 ' + label] = json.loads(profile_report.read_text())['actual']
    verified_current = ROOT / 'work/player-audio-revision-1.1.1/fixture-current/BioGame/CookedPCConsole/SFXGame.pcc'
    verified_diff = reports / 'player-1.1.1-current-idempotence.json'
    if verified_current.exists() and verified_diff.exists():
        # This exact observed profile passed native reapplication with no
        # changed/added export; do not accept arbitrary unknown hook hashes.
        assert json.loads(verified_diff.read_text()) == {'changed': [], 'added': []}
        profile_report = BASE / 'player-1.1-verified-current-hashes.json'
        inspect('checkbaseline', verified_current, stock_path, profile_report, allow_mismatch=True)
        profiles['player 1.1 verified current'] = json.loads(profile_report.read_text())['actual']
    actual_report = reports / (tag + '-preflight-script-hashes.json')
    inspect('checkbaseline', cooked / 'SFXGame.pcc', stock_path, actual_report, allow_mismatch=True)
    actual_hashes = json.loads(actual_report.read_text())['actual']
    profile = next((name for name, values in profiles.items() if actual_hashes == values), None)
    assert profile is not None, 'Weapon hooks differ from supported stock/diagnostic/player profiles. Inspect before installing.'
    selector_report = reports / (tag + '-preflight-selector.json')
    inspect('selectorcheck', cooked / 'SFXGame.pcc', selector_report, allow_mismatch=True)
    selector = json.loads(selector_report.read_text())['selected']
    assert selector in ('BioCheatManager', 'WAR_CheatManager', 'WAR_LiveCheatManager'), 'Different cheat manager must not be overwritten: ' + selector
    report = {'matches': True, 'appearanceCategories': sorted(used), 'appearanceProfiles': selected_appearances, 'tableExact': True,
              'scriptProfile': profile, 'selector': selector,
              'sourceHashes': {name: hashlib.sha256((cooked / name).read_bytes()).hexdigest() for name in ('SFXGame.pcc', 'BIOC_Materials.pcc')},
              'gameModified': False}
    (reports / (tag + '-preflight.json')).write_text(json.dumps(report, indent=2))
    print('PLAYER_FULL_PREINSTALL_BASELINE_OK:', report['scriptProfile'], '; 4 appearances match')


if __name__ == '__main__':
    main()
