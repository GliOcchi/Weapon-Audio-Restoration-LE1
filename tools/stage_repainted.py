"""Stage Repainted support from the verified 2.0 source and the local inputs."""
from pathlib import Path
import json
import re
import shutil

PROJECT = Path(__file__).resolve().parents[1]
WORK = PROJECT / 'work/repainted-2.1'
BASE = PROJECT / 'work/release-2.0/mod'
MOD = PROJECT / 'work/repainted-2.1.1/mod'
MERGE = WORK / 'visual'

shutil.copytree(BASE, MOD, dirs_exist_ok=True)
MERGE.mkdir(exist_ok=True)

visual = json.loads((WORK / 'awr/AWR_Materials.json').read_text(encoding='utf-8-sig'))
swl = {entry['path']: entry for entry in json.loads((WORK / 'swl/props.json').read_text())}
changes = []
for entry in visual['files'][0]['changes']:
    for update in entry.get('propertyupdates', []):
        if update['propertyname'] != 'm_variants':
            continue
        name = entry['entryname'].rsplit('.', 1)[-1]
        variants = next(p['items'] for p in swl[name]['properties'] if p['name'] == 'm_variants')
        assert len(variants) == 16
        row = {p['name']: p for p in variants[15]['items']}
        assert row['m_Label']['value'] == '15'
        for field in ('m_oWeaponAnimSet', 'm_oWeaponAnimTree', 'm_oPhysicsAsset'):
            assert row[field]['value'] == '0'
        materials = row['m_aMaterials']['items']
        assert len(materials) == 1
        invisible_material = materials[0]['resolved']
        mesh = row['m_oModelMesh']['resolved']
        prop_file = update['propertyasset']
        repaint = (WORK / 'awr' / prop_file).read_text().rstrip()
        assert len(re.findall(r'm_Label\s*=', repaint)) == 15
        assert repaint.endswith(')') and repaint[:-1].rstrip().endswith('}')
        addition = (
            ",\n {\n"
            f"  m_aMaterials = (MaterialInstanceConstant'{invisible_material}'),\n"
            f"  m_oModelMesh = SkeletalMesh'{mesh}',\n"
            "  m_Label = 15\n"
            " }\n)\n"
        )
        (MERGE / prop_file).write_text(repaint[:-1].rstrip() + addition)
        changes.append({'entryname': entry['entryname'], 'propertyupdates': [update]})
assert len(changes) == 4
assert visual['files'][0]['filename'] == 'BIOC_Materials.pcc'
(MERGE / 'RepaintedSWL.json').write_text(json.dumps({
    'game': 'LE1', 'files': [{'filename': 'BIOC_Materials.pcc', 'changes': changes}],
}, indent=2))

def route(source, option):
    dest = MOD / 'Options' / option / 'CookedPCConsole'
    dest.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, dest / source.name)

route(WORK / 'routes/stock/WAR_PlayerRoutingStock.pcc', 'Repainted')
route(WORK / 'routes/swl/WAR_PlayerRouting.pcc', 'RepaintedSWL')
shutil.copyfile(BASE / 'Options/SWL/AutoLoad.ini', MOD / 'Options/RepaintedSWL/AutoLoad.ini')

swl_patch = 'DLC_MOD_WeaponLoadouts[optionkey=[option=+591EBBF9]]'
joint = f'DLC_MOD_AWR;{swl_patch}'
desc = (BASE / 'moddesc.ini').read_text().replace('modver = 2.0', 'modver = 2.1.1')
stock, = re.findall(r'^altdlc = \(\((.*)\)\)$', desc, re.M)
stock = stock.replace('COND_DLC_PRESENT,ConditionalDLC=DLC_MOD_WeaponLoadouts',
                      'COND_SPECIFIC_DLC_SETUP,ConditionalDLC="+DLC_MOD_WeaponLoadouts;-DLC_MOD_AWR"')
stock = stock.replace('FriendlyName="Streamlined Weapon Loadouts compatibility"',
                      'FriendlyName="Streamlined Weapon Loadouts (standalone)"')
stock = stock.replace('NotApplicableAutoText="SWL not installed"',
                      'NotApplicableAutoText="Requires SWL without Repainted. See the combined profile below if both are installed."')
repainted = (
    'Condition=COND_DLC_PRESENT,ConditionalDLC=DLC_MOD_AWR,ModOperation=OP_ADD_FOLDERFILES_TO_CUSTOMDLC,'
    'ModAltDLC=Options/Repainted,ModDestDLC=DLC_MOD_WAR,FriendlyName="Hahne-Kedar Weapons Repainted",'
    'Description="Use Valkyrie, Eagle, Crusader and Valiant firing sounds for the HK Shadow Works N7 replacements.",'
    'OptionKey=RepaintedAudio'
)
repainted_swl = (
    f'Condition=COND_ALL_DLC_PRESENT,ConditionalDLC="{joint}",ModOperation=OP_ADD_FOLDERFILES_TO_CUSTOMDLC,'
    'ModAltDLC=Options/RepaintedSWL,ModDestDLC=DLC_MOD_WAR,FriendlyName="SWL + Repainted compatibility",'
    'Description="Use the Repainted firing sounds with the SWL invisible weapon variants.",'
    'ApplicableAutoText="SWL and Repainted detected - combined compatibility enabled",'
    'NotApplicableAutoText="Requires Repainted and the SWL Advanced Weapon Models Patch.",OptionKey=RepaintedSWLAudio'
)
visual_patch = (
    'Condition=COND_MANUAL,ModOperation=OP_APPLY_MERGEMODS,Hidden=true,'
    'MergeFiles=RepaintedSWL.m3m,FriendlyName="Repainted and SWL appearances",'
    'Description="Combine Repainted weapon appearances with the SWL invisible variants.",OptionKey=RepaintedSWLVisual,'
    'DependsOnKeys=+RepaintedSWLAudio,DependsOnMetAction=ACTION_DISALLOW_SELECT_CHECKED,'
    'DependsOnNotMetAction=ACTION_DISALLOW_SELECT'
)
desc = re.sub(r'^altdlc = .*$', f'altdlc = (({stock}),({repainted}),({repainted_swl}))', desc, flags=re.M)
desc = desc.replace('mergemods = PlayerWeaponAudio.m3m', f'mergemods = PlayerWeaponAudio.m3m\naltfiles = (({visual_patch}))')
(MOD / 'moddesc.ini').write_text(desc, encoding='utf-8')
