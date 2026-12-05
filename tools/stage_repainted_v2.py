"""Stage the Repainted 2.0 compatibility profile from verified local assets."""
import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
PREVIOUS = ROOT / 'work/repainted-2.1.1/mod'
LEGACY = ROOT / 'work/repainted-2.1'
INSPECTOR = ROOT / 'tools/Inspector/bin/Debug/net8.0/Inspector.dll'
SHOTGUN = 'BIOG_WPN_ALL_MASTER_L.Appearance.Shotgun.Default_WPN_BLS_Appr'
PIRANHA_MAT = 'WPN_BLSl_Mat_N7'
VARIANTS = 'Default_WPN_BLS_Appr.m_variants.uc'


def replace_once(text, before, after):
    if text.count(before) != 1:
        raise ValueError(f'Unexpected baseline: {before}')
    return text.replace(before, after)


def variant_rows(text):
    return [re.sub(r'\s+', '', row) for row in re.findall(r'\{[^{}]*\}', text)]


def build_visual(out):
    awr = out / 'awr'
    visual = out / 'visual-v2'
    visual.mkdir()
    manifest = json.loads((LEGACY / 'visual/RepaintedSWL.json').read_text(encoding='utf-8-sig'))
    for change in manifest['files'][0]['changes']:
        asset = change['propertyupdates'][0]['propertyasset']
        v1_rows = variant_rows((LEGACY / 'awr' / asset).read_text())
        v2_rows = variant_rows((awr / asset).read_text())
        extended = (LEGACY / 'visual' / asset).read_text()
        assert v2_rows[:15] == v1_rows and len(v1_rows) == 15
        if asset == VARIANTS:
            piranha = re.findall(r'\{[^{}]*\}', (awr / asset).read_text())[15]
            assert len(v2_rows) == 16 and PIRANHA_MAT in piranha and 'WPN_BLSl_MDL' in piranha
            piranha = re.sub(r'\bm_Label\s*=\s*15\b', 'm_Label = 16', piranha, count=1)
            extended = extended.rstrip()[:-1].rstrip() + ',\n ' + piranha + '\n)\n'
            rows = variant_rows(extended)
            assert len(rows) == 17 and 'm_Label=15' in rows[15] and PIRANHA_MAT in rows[16]
        else:
            assert v1_rows == v2_rows
        (visual / asset).write_text(extended)
    path = visual / 'Repainted2SWL.json'
    path.write_text(json.dumps(manifest, indent=2))
    subprocess.run(['dotnet', str(INSPECTOR), 'compilemerge', str(path)], check=True)


def build_runtime(out):
    runtime = out / 'warmerge'
    path = runtime / 'WAR_PlayerRouteState.RouteItem.uc'
    original = path.read_text()
    route = replace_once(original, '    local WAR_PlayerRouteState State;',
                         '    local WAR_PlayerRouteState State;\n    local bool bRepaintedShotgun;')
    guard = '''    if (Source.m_variants.Length != 15 && Source.m_variants.Length != 16)'''
    route = replace_once(route, guard, f'''    if ((Source.m_variants.Length == 16 || Source.m_variants.Length == 17)
        && Source == DynamicLoadObject("{SHOTGUN}", Class'BioAppearanceItemWeapon', TRUE))
    {{
        // Both AWR 2.0 shotgun layouts end with its standalone Piranha.
        if (Source.m_variants[Source.m_variants.Length - 1].m_Label == Source.m_variants.Length - 1
            && Source.m_variants[Source.m_variants.Length - 1].m_oModelMesh != None
            && Source.m_variants[Source.m_variants.Length - 1].m_oModelMesh.Name == 'WPN_BLSl_MDL'
            && Source.m_variants[Source.m_variants.Length - 1].m_aMaterials.Length == 1
            && Source.m_variants[Source.m_variants.Length - 1].m_aMaterials[0] != None
            && Source.m_variants[Source.m_variants.Length - 1].m_aMaterials[0].Name == '{PIRANHA_MAT}')
        {{
            bRepaintedShotgun = Source.m_variants.Length == 16
                || (Source.m_variants[15].m_Label == 15 && Source.m_variants[15].m_oWeaponAnimSet == None);
        }}
    }}
    if (Source.m_variants.Length != 15 && Source.m_variants.Length != 16 && !bRepaintedShotgun)''')
    shotgun_start = route.index(f'    if (Source == DynamicLoadObject("{SHOTGUN}"')
    shotgun_end = route.index('    if (Source == DynamicLoadObject("BIOG_WPN_ALL_MASTER_L.Appearance.Sniper_Rifle', shotgun_start)
    shotgun = route[shotgun_start:shotgun_end]
    assert shotgun.count('Source.m_variants.Length == 15') == 9
    route = route[:shotgun_start] + shotgun.replace(
        'Source.m_variants.Length == 15',
        'Source.m_variants.Length == 15 || (bRepaintedShotgun && Source.m_variants.Length == 16)') + route[shotgun_end:]
    route = replace_once(route, 'Source.m_variants.Length != Template.m_variants.Length',
                         'Source.m_variants.Length != Template.m_variants.Length + int(bRepaintedShotgun)')
    route = replace_once(route, '    Item.m_oAppearance = State.Routed;', '''    if (bRepaintedShotgun)
    {
        State.Routed.m_variants = Source.m_variants;
    }
    Item.m_oAppearance = State.Routed;''')
    manifest = json.loads((runtime / 'PlayerWeaponAudio.json').read_text())
    update, = (c for c in manifest['files'][0]['changes'] if c['entryname'] == 'WAR_PlayerRouteState.RouteItem')
    filename = 'Repainted2RouteItem.uc'
    update['scriptupdate']['scriptfilename'] = filename
    (runtime / filename).write_text(route)
    fresh = runtime / 'PlayerWeaponAudio-Repainted.json'
    fresh.write_text(json.dumps(manifest, indent=2))
    subprocess.run(['dotnet', str(INSPECTOR), 'compilemerge', str(fresh)], check=True)
    return fresh.with_suffix('.m3m')


def stage(out, awr_dlc):
    build_visual(out)
    runtime = build_runtime(out)
    mod = out / 'mod'
    if mod.exists():
        raise FileExistsError(mod)
    shutil.copytree(PREVIOUS, mod)
    shutil.copyfile(runtime, mod / 'MergeMods/PlayerWeaponAudio.m3m')
    shutil.copyfile(out / 'visual-v2/Repainted2SWL.m3m', mod / 'MergeMods/Repainted2SWL.m3m')
    desc_path = mod / 'moddesc.ini'
    desc = desc_path.read_text()

    cooked = awr_dlc / 'CookedPCConsole'
    detect_files = ('DLC_MOD_AWR_2DA.pcc', 'DLC_MOD_AWR-2DAMerge.m3da')
    paths = ';'.join(fr'BioGame\DLC\DLC_MOD_AWR\CookedPCConsole\{f}' for f in detect_files)
    sizes = ';'.join(str((cooked / f).stat().st_size) for f in detect_files)
    detect = (f'Condition=COND_SPECIFIC_SIZED_FILES,RequiredFileRelativePaths={paths},RequiredFileSizes={sizes},'
              'ModOperation=OP_NOTHING,FriendlyName="Hahne-Kedar Weapons Repainted 2.0",'
              'Description="Detect the standalone N7 Piranha equipment table.",OptionKey=Repainted2,Hidden=true')
    dependency = ('DependsOnMetAction=ACTION_DISALLOW_SELECT_CHECKED,'
                  'DependsOnNotMetAction=ACTION_DISALLOW_SELECT,Hidden=true')
    slot = ('Condition=COND_MANUAL,ModOperation=OP_ADD_FOLDERFILES_TO_CUSTOMDLC,'
            'ModAltDLC=Options\\Repainted2SWL,ModDestDLC=DLC_MOD_WAR,FriendlyName="Piranha and SWL shotgun slots",'
            'Description="Keep both the N7 Piranha and SWL invisible shotgun appearances.",'
            'OptionKey=Repainted2SWLSlot,DependsOnKeys=+RepaintedSWLAudio;+Repainted2,' + dependency)
    visual = ('Condition=COND_MANUAL,ModOperation=OP_APPLY_MERGEMODS,MergeFiles=Repainted2SWL.m3m,'
              'FriendlyName="Repainted 2.0 and SWL appearances",Description="Combine both shotgun slots.",'
              'OptionKey=Repainted2SWLVisual,DependsOnKeys=+RepaintedSWLAudio;+Repainted2,' + dependency)
    desc = replace_once(desc, 'OptionKey=RepaintedSWLVisual,DependsOnKeys=+RepaintedSWLAudio,',
                        'OptionKey=RepaintedSWLVisual,DependsOnKeys=+RepaintedSWLAudio;-Repainted2,')
    desc = replace_once(desc, 'Hidden=true))\n\n[CUSTOMDLC]', f'Hidden=true),({visual}))\n\n[CUSTOMDLC]')
    desc = replace_once(desc, 'altdlc = ((', f'altdlc = (({detect}),(')
    desc = replace_once(desc, 'OptionKey=RepaintedSWLAudio))', f'OptionKey=RepaintedSWLAudio),({slot}))')
    desc = replace_once(desc, 'Use Valkyrie, Eagle, Crusader and Valiant firing sounds for the HK Shadow Works N7 replacements.',
                        'Use the matching LE3 firing sounds for the HK Shadow Works N7 weapons and the standalone N7 Piranha in Repainted 2.0.')
    desc_path.write_text(desc)
    merge_dir = mod / 'Options/Repainted2SWL/CookedPCConsole'
    merge_dir.mkdir(parents=True)
    package = 'WAR_Repainted2SWL_2DA.pcc'
    subprocess.run(['pwsh', '-NoProfile', '-File', str(ROOT / 'tools/build_repainted_piranha_2da.ps1'),
                    str(cooked / detect_files[0]), str(merge_dir / package)], check=True)
    manifests = json.loads((cooked / detect_files[1]).read_text(encoding='utf-8-sig'))
    table, = (t for t in manifests[0]['mergetables'] if 'Items_ItemEffectLevels' in t)
    (merge_dir / 'DLC_MOD_WAR-Repainted2SWL-2DAMerge.m3da').write_text(json.dumps([{
        'comment': 'Keep the SWL invisible shotgun in slot 15 and move the N7 Piranha to slot 16.',
        'packagefile': 'Engine.pcc', 'mergepackagefile': package, 'mergetables': [table],
    }], indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    parser.add_argument('awr_dlc', type=Path)
    args = parser.parse_args()
    out = args.out.resolve()
    assert out.is_relative_to(ROOT / 'work')
    stage(out, args.awr_dlc.resolve())
