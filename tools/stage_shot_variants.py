"""Add the dedicated Lancer route to both LE1 WAR routing merges."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess

from stage_repainted_v2 import replace_once


ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'work/release-2.1.3-without-mako'
INSPECTOR = ROOT / 'tools/Inspector/bin/Debug/net8.0/Inspector.dll'
ROUTE = 'WAR_PlayerRouteState.RouteItem'


def add_lancer_route(route, use_stock, manufacturer):
    mesh_guard = "        if (Item.GetSkeletalMesh().Name == 'WPN_ASLa_MDL')\n        {\n"
    old = mesh_guard + f'            if ({use_stock})'
    new = mesh_guard + f'''            if ({manufacturer})
            {{
                if ({use_stock})
                {{
                    Template = BioAppearanceItemWeapon(DynamicLoadObject("WAR_PlayerRoutingStock.WARP_warp_lancer_Appearance", Class'BioAppearanceItemWeapon', TRUE));
                }}
                else
                {{
                    Template = BioAppearanceItemWeapon(DynamicLoadObject("WAR_PlayerRouting.WARP_warp_lancer_Appearance", Class'BioAppearanceItemWeapon', TRUE));
                }}
            }}
            else if ({use_stock})'''
    return replace_once(route, old, new)


def stage(output, libraries):
    runtime = BASE / 'Inspector.runtimeconfig.json'
    env = dict(os.environ, ME3_LIBRARIES=str(libraries))

    def inspector(*args):
        cmd = ['dotnet', 'exec', '--runtimeconfig', str(runtime), str(INSPECTOR), *map(str, args)]
        subprocess.run(cmd, check=True, env=env)

    mod = output / 'mod'
    if not mod.exists():
        shutil.copytree(BASE / 'mod', mod)
    merge = mod / 'MergeMods'
    for name, use_stock, manufacturer in (
        ('PlayerWeaponAudio', 'Source.m_variants.Length == 15', 'Item.m_manufacturer == 327'),
        ('WACRouting', 'bUseStockRouting', 'Item.m_manufacturer == 327 || (bConsistency && Item.m_manufacturer == 650)'),
    ):
        folder = output / name
        folder.mkdir(exist_ok=True)
        inspector('decompilemerge', BASE / 'mod/MergeMods' / (name + '.m3m'), folder)
        manifest, = folder.glob('*.json')
        data = json.loads(manifest.read_text(encoding='utf-8-sig'))
        item, = [c for file in data['files'] for c in file['changes'] if c['entryname'] == ROUTE]
        script = folder / item['scriptupdate']['scriptfilename']
        script.write_text(add_lancer_route(script.read_text(encoding='utf-8-sig'), use_stock, manufacturer), encoding='utf-8')
        inspector('compilemerge', manifest)
        shutil.copyfile(manifest.with_suffix('.m3m'), merge / (name + '.m3m'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('output', type=Path)
    parser.add_argument('manager_libraries', type=Path)
    args = parser.parse_args()
    assert args.output.resolve().is_relative_to(ROOT / 'work')
    stage(args.output.resolve(), args.manager_libraries.resolve())
