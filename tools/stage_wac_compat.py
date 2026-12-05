"""Build WAR 2.1.3 from the supported WAC and SWL merge inputs."""
import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess

from stage_frontier_compat import MODELS, compile_merge, rows
from stage_repainted_v2 import ROOT, replace_once, variant_rows

BASE = ROOT / 'work/release-2.0/mod'
PREVIOUS = ROOT / 'work/release-2.1.2/mod'
M3_RUNTIME = ROOT / 'work/frontier-compat/Inspector.runtimeconfig.json'
WAC_DLC = 'DLC_MOD_WAC'
SWL_DLC = 'DLC_MOD_WeaponLoadouts'


def manifest(source):
    return json.loads(source.read_text(encoding='utf-8-sig'))


def compile_changes(out, name, package, changes):
    location = out / f'{name}.json'
    location.write_text(json.dumps({
        'game': 'LE1', 'files': [{'filename': package, 'changes': changes}],
    }, indent=2), encoding='utf-8')
    return compile_merge(location)


def build_visual(out, source):
    swl = {entry['path']: entry for entry in manifest(source / 'swl/props.json')}
    frontier = source / 'FMW_Weapons'
    frontier_manifest = manifest(frontier / 'FMW_Weapons.json')
    rifle = source / 'WAC_Typhoon/WAC_Typhoon.json'
    rifle_update, = (p for f in manifest(rifle)['files'] for c in f['changes']
                     for p in c.get('propertyupdates', []) if p['propertyname'] == 'm_variants')
    changes = []
    for category, (mesh, material) in MODELS.items():
        name = f'Default_WPN_{category}_Appr'
        filename = f'{name}.m_variants.uc'
        shape = rows((frontier / filename).read_text(encoding='utf-8-sig'))
        if category == 'ASL':
            rifle_rows = rows(rifle_update['propertyvalue'])
            assert variant_rows(''.join(rifle_rows[:-1])) == variant_rows(''.join(shape))
            assert 'WPN_ASLp_MDL_Typhoon' in rifle_rows[17] and 'WPN_ASLp_Mat_Typhoon' in rifle_rows[17]
            shape = rifle_rows
        assert len(shape) == (18 if category == 'ASL' else 17)
        assert all(re.search(rf'\bm_Label\s*=\s*{i}\b', row) for i, row in enumerate(shape))
        assert f'WPN_{mesh}_MDL' in shape[16] and material in shape[16]
        if category == 'BLS':
            assert 'WPN_BLSl_Mat_N7' in shape[15] and 'WPN_BLSl_MDL' in shape[15]

        invisible_prop, = (p for p in swl[name]['properties'] if p['name'] == 'm_variants')
        assert len(invisible_prop['items']) == 16
        invisible = {p['name']: p for p in invisible_prop['items'][15]['items']}
        assert invisible['m_Label']['value'] == '15'
        assert all(invisible[k]['value'] == '0' for k in ('m_oWeaponAnimSet', 'm_oWeaponAnimTree', 'm_oPhysicsAsset'))
        invisible_mat, = invisible['m_aMaterials']['items']
        assert invisible_mat['resolved'].endswith('.WPN_ASLb_MAT_7a')
        invisible_row = (
            "{\n  m_aMaterials = (MaterialInstanceConstant'" + invisible_mat['resolved'] + "'),\n"
            "  m_oModelMesh = SkeletalMesh'" + invisible['m_oModelMesh']['resolved'] + "',\n"
            "  m_Label = 15\n }"
        )
        moved = re.sub(r'\bm_Label\s*=\s*15\b', f'm_Label = {len(shape)}', shape[15], count=1)
        combined = shape[:15] + [invisible_row] + shape[16:] + [moved]
        (out / filename).write_text('(\n ' + ',\n '.join(combined) + '\n)\n', encoding='utf-8')
        target, = (c['entryname'] for f in frontier_manifest['files']
                   for c in f['changes'] if c['entryname'].endswith('.' + name))
        changes.append({'entryname': target, 'propertyupdates': [{
            'propertyname': 'm_variants', 'propertytype': 'ArrayProperty', 'propertyasset': filename,
        }]})
    return compile_changes(out, 'WACSWLAppearances', 'BIOC_Materials.pcc', changes)


def build_route(out, source):
    route_name = 'WAR_PlayerRouteState.RouteItem.uc'
    route = (source / 'base-route' / route_name).read_text()
    route = replace_once(route, '    local WAR_PlayerRouteState State;',
                         '    local WAR_PlayerRouteState State;\n    local bool bConsistency;'
                         '\n    local bool bUseStockRouting;\n    local bool bTyphoon;'
                         '\n    local int StockWACLength;\n    local int PiranhaIndex;')
    signatures = '\n            || '.join(
        f"(Source.Name == 'Default_WPN_{category}_Appr'"
        f" && Source.m_variants[16].m_oModelMesh.Name == 'WPN_{mesh}_MDL'"
        f" && Source.m_variants[16].m_aMaterials[0].Name == '{material}')"
        for category, (mesh, material) in MODELS.items()
    )
    route = replace_once(route, '    if (Source.m_variants.Length != 15 && Source.m_variants.Length != 16)', f'''    // WAC keeps Frontier at 16 and its dedicated Typhoon at 17.
    StockWACLength = 17 + int(Source.Name == 'Default_WPN_ASL_Appr');
    if ((Source.m_variants.Length == StockWACLength || Source.m_variants.Length == StockWACLength + 1)
        && Source.m_variants[16].m_Label == 16
        && Source.m_variants[16].m_oModelMesh != None
        && Source.m_variants[16].m_aMaterials.Length == 1
        && Source.m_variants[16].m_aMaterials[0] != None)
    {{
        bConsistency = {signatures};
        if (bConsistency && Source.Name == 'Default_WPN_ASL_Appr')
        {{
            bConsistency = Source.m_variants[17].m_Label == 17
                && Source.m_variants[17].m_oModelMesh != None
                && Source.m_variants[17].m_oModelMesh.Name == 'WPN_ASLp_MDL_Typhoon'
                && Source.m_variants[17].m_aMaterials.Length == 1
                && Source.m_variants[17].m_aMaterials[0] != None
                && Source.m_variants[17].m_aMaterials[0].Name == 'WPN_ASLp_Mat_Typhoon';
        }}
        if (bConsistency && Source.m_variants.Length == StockWACLength + 1)
        {{
            bConsistency = Source.m_variants[15].m_Label == 15 && Source.m_variants[15].m_oWeaponAnimSet == None
                && Source.m_variants[15].m_aMaterials.Length == 1
                && Source.m_variants[15].m_aMaterials[0] != None
                && Source.m_variants[15].m_aMaterials[0].Name == 'WPN_ASLb_MAT_7a'
                && Source.m_variants[StockWACLength].m_Label == StockWACLength;
        }}
        if (bConsistency && Source.Name == 'Default_WPN_BLS_Appr')
        {{
            PiranhaIndex = 15 + 2 * int(Source.m_variants.Length > StockWACLength);
            bConsistency = Source.m_variants[PiranhaIndex].m_Label == PiranhaIndex
                && Source.m_variants[PiranhaIndex].m_oModelMesh != None
                && Source.m_variants[PiranhaIndex].m_oModelMesh.Name == 'WPN_BLSl_MDL'
                && Source.m_variants[PiranhaIndex].m_aMaterials.Length == 1
                && Source.m_variants[PiranhaIndex].m_aMaterials[0] != None
                && Source.m_variants[PiranhaIndex].m_aMaterials[0].Name == 'WPN_BLSl_Mat_N7';
        }}
    }}
    if (Source.m_variants.Length != 15 && Source.m_variants.Length != 16 && !bConsistency)''')
    route, count = re.subn(r'if \(Source\.m_variants\.Length == 15\)', 'if (bUseStockRouting)', route)
    assert count == 37
    before = '    if (Source == DynamicLoadObject("BIOG_WPN_ALL_MASTER_L.Appearance.Assault_Rifle'
    offset = route.index(before)
    route = route[:offset] + '''    bUseStockRouting = Source.m_variants.Length == 15
        || (bConsistency && Source.m_variants.Length == StockWACLength);
''' + route[offset:]
    typhoon = "if (Item.GetSkeletalMesh().Name == 'WPN_ASLp_MDL')"
    route = replace_once(route, '        ' + typhoon, f'''        if (bConsistency && Item.GetSkeletalMesh().Name == 'WPN_ASLp_MDL_Typhoon')
        {{
            bTyphoon = TRUE;
            Template = BioAppearanceItemWeapon(DynamicLoadObject("WAR_WACTyphoon.WARP_warp_aslp_Appearance", Class'BioAppearanceItemWeapon', TRUE));
        }}
        else {typhoon}''')
    route = replace_once(route, 'Source.m_variants.Length != Template.m_variants.Length',
                         'Template.m_variants.Length != 15 + int(!bUseStockRouting && !bTyphoon)')
    route = replace_once(route, '    Item.m_oAppearance = State.Routed;', '''    if (bConsistency)
    {
        State.Routed.m_variants = Source.m_variants;
    }
    Item.m_oAppearance = State.Routed;''')
    (out / route_name).write_text(route, encoding='utf-8')
    return compile_changes(out, 'WACRouting', 'SFXGame.pcc', [{
        'entryname': 'WAR_PlayerRouteState.RouteItem', 'scriptupdate': {'scriptfilename': route_name},
    }])


def option(fields):
    return '(' + ','.join(f'{key}={value}' for key, value in fields.items()) + ')'


def dlc_option(key, condition, test, name, description, folder):
    fields = dict(Condition=condition, ConditionalDLC=f'"{test}"',
                  ModOperation='OP_ADD_FOLDERFILES_TO_CUSTOMDLC',
                  FriendlyName=f'"{name}"', Description=f'"{description}"', OptionKey=key,
                  ModAltDLC=f'Options\\{folder}', ModDestDLC='DLC_MOD_WAR')
    return option(fields)


def merge_option(key, name, dependency, filename):
    return option(dict(
        Condition='COND_MANUAL', ModOperation='OP_APPLY_MERGEMODS', MergeFiles=filename,
        FriendlyName=f'"{name}"', Description=f'"{name}"', OptionKey=key, DependsOnKeys=f'+{dependency}',
        DependsOnMetAction='ACTION_DISALLOW_SELECT_CHECKED',
        DependsOnNotMetAction='ACTION_DISALLOW_SELECT', Hidden='true',
    ))


def stage(out, source, wac_dlc):
    for profile in ('visual', 'wac-route'):
        (out / profile).mkdir()
    shutil.copyfile(M3_RUNTIME, out / 'Inspector.runtimeconfig.json')
    merges = [build_route(out / 'wac-route', source), build_visual(out / 'visual', source)]
    mod = out / 'mod'
    shutil.copytree(PREVIOUS / 'DLC_MOD_WAR', mod / 'DLC_MOD_WAR')
    for old, new in [('SWL', 'SWL'), ('Repainted', 'WAC'), ('RepaintedSWL', 'WACSWL')]:
        shutil.copytree(PREVIOUS / 'Options' / old, mod / 'Options' / new)
    merge_dir = mod / 'MergeMods'
    merge_dir.mkdir()
    for merge in [BASE / 'MergeMods/PlayerWeaponAudio.m3m', *merges]:
        shutil.copyfile(merge, merge_dir / merge.name)

    wac_option = mod / 'Options/WAC'
    typhoon = wac_option / 'CookedPCConsole/WAR_WACTyphoon.pcc'
    subprocess.run(['pwsh', '-NoProfile', '-File', str(ROOT / 'tools/build_wac_typhoon_route.ps1'),
                    str(BASE / 'DLC_MOD_WAR/CookedPCConsole/WAR_PlayerRoutingStock.pcc'),
                    str(typhoon)], check=True)
    stock_autoload = (mod / 'DLC_MOD_WAR/AutoLoad.ini').read_text()
    (wac_option / 'AutoLoad.ini').write_text(replace_once(
        stock_autoload, 'GlobalTalkTable1', 'GlobalPackage3 = WAR_WACTyphoon\nGlobalTalkTable1'), encoding='utf-8')
    joint = mod / 'Options/WACSWL'
    (joint / 'AutoLoad.ini').write_text(replace_once(
        (joint / 'AutoLoad.ini').read_text(), 'GlobalTalkTable1',
        'GlobalPackage4 = WAR_WACTyphoon\nGlobalTalkTable1'), encoding='utf-8')
    # Both WAC profiles share the same Typhoon and stock route data.
    cooked = joint / 'CookedPCConsole'
    wac_cooked = wac_dlc / 'CookedPCConsole'
    table_filename = 'WAR_WACSWL_2DA.pcc'
    subprocess.run(['pwsh', '-NoProfile', '-File', str(ROOT / 'tools/build_repainted_piranha_2da.ps1'),
                    str(wac_cooked / 'DLC_MOD_WAC_2DA.pcc'), str(cooked / table_filename),
                    '-AppearanceSlot', '17'], check=True)
    wac_table, = (t for job in manifest(wac_cooked / 'DLC_MOD_WAC-2DAMerge.m3da')
                  for t in job['mergetables'] if t.endswith('Items_ItemEffectLevels_part_1'))
    (cooked / 'DLC_MOD_WAR-WACSWL-2DAMerge.m3da').write_text(json.dumps([{
        'comment': 'Move only the N7 Piranha to slot 17 for SWL.',
        'packagefile': 'Engine.pcc', 'mergepackagefile': table_filename, 'mergetables': [wac_table],
    }], indent=2), encoding='utf-8')

    altdlc = [
        dlc_option('SWLCompatibility', 'COND_SPECIFIC_DLC_SETUP', f'+{SWL_DLC};-{WAC_DLC}',
                   'Streamlined Weapon Loadouts', 'Keeps the SWL invisible weapon appearances.', 'SWL'),
        dlc_option('WACAudio', 'COND_DLC_PRESENT', WAC_DLC,
                   'Weapon & Armor Consistency', 'Restores matching firing audio for Frontier and Shadow Works N7 weapons.', 'WAC'),
        dlc_option('WACSWLAudio', 'COND_ALL_DLC_PRESENT', f'{WAC_DLC};{SWL_DLC}[optionkey=[option=+591EBBF9]]',
                   'Weapon & Armor Consistency + SWL', 'Keeps both the WAC weapons and the SWL invisible variants.', 'WACSWL'),
    ]
    altfiles = [
        merge_option('WACRoute', 'Weapon & Armor Consistency audio routing', 'WACAudio', merges[0].name),
        merge_option('WACSWLVisual', 'Weapon & Armor Consistency and SWL appearances', 'WACSWLAudio', merges[1].name),
    ]
    desc = (BASE / 'moddesc.ini').read_text().replace('modver = 2.0', 'modver = 2.1.3')
    desc = replace_once(desc, 'mergemods = PlayerWeaponAudio.m3m',
                        'mergemods = PlayerWeaponAudio.m3m\naltfiles = (' + ','.join(altfiles) + ')')
    desc, count = re.subn(r'^altdlc = .*$', lambda _: 'altdlc = (' + ','.join(altdlc) + ')', desc, flags=re.M)
    assert count == 1
    (mod / 'moddesc.ini').write_text(desc, encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    parser.add_argument('source', type=Path, help='Local decompiled compatibility inputs')
    parser.add_argument('wac_dlc', type=Path)
    args = parser.parse_args()
    output = args.out.resolve()
    assert output.is_relative_to(ROOT / 'work')
    output.mkdir()
    stage(output, args.source.resolve(), args.wac_dlc.resolve())
