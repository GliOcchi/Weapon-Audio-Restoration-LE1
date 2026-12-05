"""Stage automatic Frontier compatibility on the verified WAR/Repainted baseline."""
import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess

from stage_repainted_v2 import INSPECTOR, LEGACY, ROOT, replace_once, variant_rows

BASE = ROOT / 'work/repainted-2.0-compat'
MODELS = {
    'ASL': ('ASLa', 'WPN_ASLa_MAT_6a'),
    'PST': ('PSTa', 'WPN_PSTa_Mat_6a'),
    'BLS': ('BLSa', 'WPN_BLSa_Mat_6a'),
    'SNP': ('SNPa', 'WPN_SNPa_Mat_6a'),
}


def rows(text):
    return re.findall(r'\{[^{}]*\}', text)


def compile_merge(path):
    command = ['dotnet']
    runtime_config = path.parents[1] / 'Inspector.runtimeconfig.json'
    if runtime_config.is_file():
        command.extend(['exec', '--runtimeconfig', str(runtime_config)])
    subprocess.run([*command, str(INSPECTOR), 'compilemerge', str(path)], check=True)
    return path.with_suffix('.m3m')


def build_visual(out, frontier):
    visual = out / 'visual'
    visual.mkdir()
    manifest = json.loads((LEGACY / 'visual/RepaintedSWL.json').read_text(encoding='utf-8-sig'))
    for change in manifest['files'][0]['changes']:
        filename = change['propertyupdates'][0]['propertyasset']
        category = filename.split('_')[2]
        source = (frontier / filename).read_text()
        original = rows(source)
        assert len(original) == 17
        assert all(re.search(rf'\bm_Label\s*=\s*{i}\b', r) for i, r in enumerate(original))
        mesh, material = MODELS[category]
        assert f'WPN_{mesh}_MDL' in original[16] and material in original[16]
        if category == 'BLS':
            assert 'WPN_BLSl_Mat_N7' in original[15]
        invisible = rows((LEGACY / 'visual' / filename).read_text())[15]
        assert 'WPN_ASLb_MAT_7a' in invisible and re.search(r'\bm_Label\s*=\s*15\b', invisible)
        displaced = re.sub(r'\bm_Label\s*=\s*15\b', 'm_Label = 17', original[15], count=1)
        merged = original[:15] + [invisible, original[16], displaced]
        rendered = '(\n ' + ',\n '.join(merged) + '\n)\n'
        result = variant_rows(rendered)
        assert len(result) == 18 and result[:15] == variant_rows(source)[:15]
        assert result[16] == variant_rows(source)[16]
        (visual / filename).write_text(rendered)
    path = visual / 'FrontierSWL.json'
    path.write_text(json.dumps(manifest, indent=2))
    return compile_merge(path)


def build_runtime(out):
    runtime = out / 'runtime'
    runtime.mkdir()
    source = BASE / 'warmerge'
    shutil.copyfile(source / 'WAR_PlayerCode.pcc', runtime / 'WAR_PlayerCode.pcc')
    manifest = json.loads((source / 'PlayerWeaponAudio.json').read_text())
    changes = manifest['files'][0]['changes']
    for change in changes:
        script = change.get('scriptupdate', {}).get('scriptfilename')
        if script and change['entryname'] != 'WAR_PlayerRouteState.RouteItem':
            shutil.copyfile(source / script, runtime / script)
    route = (source / 'Repainted2RouteItem.uc').read_text()
    route = replace_once(route, '    local bool bRepaintedShotgun;',
                         '    local bool bRepaintedShotgun;\n    local bool bFrontier;\n    local bool bUseStockRouting;')
    guard = '    if (Source.m_variants.Length != 15 && Source.m_variants.Length != 16 && !bRepaintedShotgun)'
    signatures = '\n            || '.join(
        f"(Source.Name == 'Default_WPN_{category}_Appr'"
        f" && Source.m_variants[16].m_oModelMesh.Name == 'WPN_{mesh}_MDL'"
        f" && Source.m_variants[16].m_aMaterials[0].Name == '{material}')"
        for category, (mesh, material) in MODELS.items())
    route = replace_once(route, guard, f'''    // Frontier keeps its NPC and inventory variant at index 16 in both profiles.
    if ((Source.m_variants.Length == 17 || Source.m_variants.Length == 18)
        && Source.m_variants[16].m_Label == 16
        && Source.m_variants[16].m_oModelMesh != None
        && Source.m_variants[16].m_aMaterials.Length == 1
        && Source.m_variants[16].m_aMaterials[0] != None)
    {{
        bFrontier = {signatures};
        if (bFrontier && Source.m_variants.Length == 18)
        {{
            bFrontier = Source.m_variants[15].m_Label == 15 && Source.m_variants[15].m_oWeaponAnimSet == None
                && Source.m_variants[15].m_aMaterials.Length == 1
                && Source.m_variants[15].m_aMaterials[0] != None
                && Source.m_variants[15].m_aMaterials[0].Name == 'WPN_ASLb_MAT_7a'
                && Source.m_variants[17].m_Label == 17;
        }}
    }}
    if (Source.m_variants.Length != 15 && Source.m_variants.Length != 16 && !bRepaintedShotgun && !bFrontier)''')
    guard_end = '    if (Source == DynamicLoadObject("BIOG_WPN_ALL_MASTER_L.Appearance.Assault_Rifle'
    i = route.index(guard_end)
    selection, count = re.subn(r'if \(Source\.m_variants\.Length == 15(?: \|\| \(bRepaintedShotgun && Source\.m_variants\.Length == 16\))?\)',
                               'if (bUseStockRouting)', route[i:])
    assert count == 37
    route = route[:i] + '''    bUseStockRouting = Source.m_variants.Length == 15
        || (bRepaintedShotgun && Source.m_variants.Length == 16)
        || (bFrontier && Source.m_variants.Length == 17);
''' + selection
    route = replace_once(route, ' + int(bRepaintedShotgun)', ' + int(bRepaintedShotgun) + (2 * int(bFrontier))')
    route = replace_once(route, '    if (bRepaintedShotgun)\n    {\n        State.Routed.m_variants',
                          '    if (bRepaintedShotgun || bFrontier)\n    {\n        State.Routed.m_variants')
    scriptname = 'WAR_PlayerRouteState.RouteItem.uc'
    (runtime / scriptname).write_text(route)
    next(c for c in changes if c['entryname'] == 'WAR_PlayerRouteState.RouteItem')['scriptupdate']['scriptfilename'] = scriptname
    path = runtime / 'PlayerWeaponAudio.json'
    path.write_text(json.dumps(manifest, indent=2))
    return compile_merge(path)


def stage(out, awr_dlc):
    visual = build_visual(out, out / 'input/FMW_Weapons')
    runtime = build_runtime(out)
    mod = out / 'mod'
    shutil.copytree(BASE / 'mod', mod)
    shutil.copyfile(visual, mod / 'MergeMods/FrontierSWL.m3m')
    shutil.copyfile(runtime, mod / 'MergeMods/PlayerWeaponAudio.m3m')
    desc_path = mod / 'moddesc.ini'
    desc = desc_path.read_text()
    desc = replace_once(desc, 'modver = 2.1.1', 'modver = 2.1.2')
    detect = ('Condition=COND_DLC_PRESENT,ConditionalDLC=DLC_MOD_FrontierMarine,ModOperation=OP_NOTHING,'
              'FriendlyName="Alliance Frontier Weapons",Description="Detect installed Frontier weapons.",OptionKey=FrontierDetected,Hidden=true')
    depends = ('DependsOnKeys=+RepaintedSWLAudio;+Repainted2;+FrontierDetected,'
               'DependsOnMetAction=ACTION_DISALLOW_SELECT_CHECKED,DependsOnNotMetAction=ACTION_DISALLOW_SELECT,Hidden=true')
    visual = ('Condition=COND_MANUAL,ModOperation=OP_APPLY_MERGEMODS,MergeFiles=FrontierSWL.m3m,'
              'FriendlyName="Frontier and SWL appearances",Description="Preserve both weapon appearance sets.",'
              'OptionKey=FrontierSWLVisual,' + depends)
    slot = ('Condition=COND_MANUAL,ModOperation=OP_ADD_FOLDERFILES_TO_CUSTOMDLC,'
            'ModAltDLC=Options\\FrontierSWL,ModDestDLC=DLC_MOD_WAR,FriendlyName="Frontier and SWL shotgun slots",'
            'Description="Use the dedicated Piranha appearance.",OptionKey=FrontierSWLSlot,' + depends)
    for option in ('Repainted2SWLVisual', 'Repainted2SWLSlot'):
        desc = replace_once(desc, f'OptionKey={option},DependsOnKeys=+RepaintedSWLAudio;+Repainted2,',
                            f'OptionKey={option},DependsOnKeys=+RepaintedSWLAudio;+Repainted2;-FrontierDetected,')
    desc = replace_once(desc, 'Hidden=true))\n\n[CUSTOMDLC]', f'Hidden=true),({visual}))\n\n[CUSTOMDLC]')
    desc = replace_once(desc, 'altdlc = ((', f'altdlc = (({detect}),(').rstrip()
    assert desc.endswith('Hidden=true))')
    desc_path.write_text(desc[:-1] + f',({slot}))\n')
    old = mod / 'Options/Repainted2SWL/CookedPCConsole'
    new = mod / 'Options/FrontierSWL/CookedPCConsole'
    new.mkdir(parents=True)
    package = 'WAR_Repainted2SWL_2DA.pcc'
    subprocess.run(['pwsh', '-NoProfile', '-File', str(ROOT / 'tools/build_repainted_piranha_2da.ps1'),
                    str(awr_dlc / 'CookedPCConsole/DLC_MOD_AWR_2DA.pcc'), str(new / package),
                    '-AppearanceSlot', '17'], check=True)
    filename = 'DLC_MOD_WAR-Repainted2SWL-2DAMerge.m3da'
    table = json.loads((old / filename).read_text())
    table[0]['comment'] = 'Keep SWL at slot 15 and Frontier at slot 16. Move the N7 Piranha to slot 17.'
    (new / filename).write_text(json.dumps(table, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    parser.add_argument('awr_dlc', type=Path)
    args = parser.parse_args()
    out = args.out.resolve()
    assert out.is_relative_to(ROOT / 'work')
    stage(out, args.awr_dlc.resolve())
