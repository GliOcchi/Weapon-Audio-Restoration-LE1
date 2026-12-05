"""Generate automatic, player-only routes from the verified Full model manifest."""
from pathlib import Path
import argparse
import json
import re


def function(text, name):
    match = re.search(r"^public[^\n]*\bfunction\s+(?:\w+\s+)?" + name + r"\(", text, re.M)
    if match is None:
        raise ValueError(name)
    start = text.index("{", match.start())
    depth, end = 1, start + 1
    while depth:
        depth += (text[end] == "{") - (text[end] == "}")
        end += 1
    return text[match.start():end]

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'work/player-full/runtime'


def main():
    global OUT
    parser = argparse.ArgumentParser()
    parser.add_argument('--manifest', type=Path, default=ROOT / 'work/player-full/rendered.json')
    parser.add_argument('--out', type=Path, default=OUT)
    parser.add_argument('--standard-full', action='store_true', help='Select independently validated 15/16-variant routing packages.')
    options = parser.parse_args()
    OUT = options.out.resolve()
    assert OUT.is_relative_to(ROOT / 'work')
    OUT.mkdir(exist_ok=True)
    jobs = json.loads(options.manifest.read_text())
    old = (ROOT / 'src/live-route/WAR_LiveRouteState.uc').read_text()
    validation = old[old.index('private static function bool ValidateDuplicate'):old.index('public static function ReconcileWeapon')]
    restore = function(old, 'RestoreItem').replace('WAR_LiveRouteState', 'WAR_PlayerRouteState').replace('AWAR3|', 'WARP|')
    select = []
    for category, code in [('Assault_Rifle', 'ASL'), ('Pistol', 'PST'), ('Shotgun', 'BLS'), ('Sniper_Rifle', 'SNP')]:
        source = f'BIOG_WPN_ALL_MASTER_L.Appearance.{category}.Default_WPN_{code}_Appr'
        select.append(f'''    if (Source == DynamicLoadObject("{source}", Class'BioAppearanceItemWeapon', TRUE))
    {{''')
        for j in jobs:
            if category not in j['categories']:
                continue
            mesh = j['mesh'].split('.')[-1]
            template_load = f'Template = BioAppearanceItemWeapon(DynamicLoadObject("WAR_PlayerRouting.WARP_{j["bank"]}_Appearance", Class\'BioAppearanceItemWeapon\', TRUE));'
            if options.standard_full:
                stock_load = template_load.replace('WAR_PlayerRouting.', 'WAR_PlayerRoutingStock.')
                template_load = f'''if (Source.m_variants.Length == 15)
            {{
                {stock_load}
            }}
            else
            {{
                {template_load}
            }}'''
            select.append(f'''        if (Item.GetSkeletalMesh().Name == '{mesh}')
        {{
            {template_load}
        }}''')
        select.append('    }')
    route = '''public static function bool RouteItem(BioItemWeaponRanged Item, Pawn OwnerPawn)
{
    local BioAppearanceItemWeapon Source;
    local BioAppearanceItemWeapon Template;
    local WAR_PlayerRouteState State;

    if (Item == None || Item.m_oAppearance == None)
    {
        return FALSE;
    }
    if (!IsEnabled(OwnerPawn))
    {
        return RestoreItem(Item);
    }
    State = WAR_PlayerRouteState(Item.m_oAppearance.Outer);
    if (State != None)
    {
        if (State.RoutedItem == Item && State.RoutedPawn == OwnerPawn && State.Routed == Item.m_oAppearance)
        {
            return FALSE;
        }
        RestoreItem(Item);
    }
    Source = BioAppearanceItemWeapon(Item.m_oAppearance);
    if (Source == None || Item.GetSkeletalMesh() == None)
    {
        return FALSE;
    }
''' + '\n'.join(select) + '''
    if (Template == None || Source.m_variants.Length != Template.m_variants.Length || Source.m_vfxSpecs.Length != Template.m_vfxSpecs.Length)
    {
        return FALSE;
    }
    State = new (Item) Class'WAR_PlayerRouteState';
    State.RoutedItem = Item;
    State.RoutedPawn = BioPawn(OwnerPawn);
    State.Original = Source;
    State.Routed = BioAppearanceItemWeapon(Item.BioDuplicate(Template, State));
    if (State.Routed == None || State.Routed == Template || State.Routed.Outer != State || !ValidateDuplicate(Template, State.Routed))
    {
        LogInternal("WARP|result=FAIL|stage=duplicate|item=" $ Item);
        return FALSE;
    }
    Item.m_oAppearance = State.Routed;
    LogInternal("WARP|stage=route|item=" $ Item $ "|manufacturer=" $ Item.m_manufacturer $ "|pawn=" $ OwnerPawn $ "|mesh=" $ Item.GetSkeletalMesh() $ "|template=" $ Template $ "|audio_changed=TRUE|player_only=TRUE");
    return TRUE;
}
'''
    if options.standard_full:
        anchor = '    if (Source == DynamicLoadObject('
        start = route.index(anchor)
        route = route[:start] + '''    if (Source.m_variants.Length != 15 && Source.m_variants.Length != 16)
    {
        LogInternal("WARP|stage=skip|reason=unsupported_variants|count=" $ Source.m_variants.Length);
        return FALSE;
    }
''' + route[start:]
        route = route.replace('    if (Template == None || Source.m_variants.Length != Template.m_variants.Length || Source.m_vfxSpecs.Length != Template.m_vfxSpecs.Length)\n    {\n        return FALSE;',
                              '    if (Template == None || Source.m_variants.Length != Template.m_variants.Length || Source.m_vfxSpecs.Length != Template.m_vfxSpecs.Length)\n    {\n        LogInternal("WARP|stage=skip|reason=template_mismatch|variants=" $ Source.m_variants.Length $ "|vfx=" $ Source.m_vfxSpecs.Length);\n        return FALSE;')
    header = '''class WAR_PlayerRouteState extends Object transient;

var transient BioItemWeaponRanged RoutedItem;
var transient BioAppearanceItemWeapon Original;
var transient BioAppearanceItemWeapon Routed;
var transient BioPawn RoutedPawn;

public static function bool IsEnabled(Pawn OwnerPawn)
{
    local BioPlayerController PC;

    if (OwnerPawn == None || !OwnerPawn.IsHumanControlled())
    {
        return FALSE;
    }
    PC = BioPlayerController(OwnerPawn.Controller);
    return PC != None && PC.Pawn == OwnerPawn;
}

'''
    reconcile = '''public static function ReconcileWeapon(BioWeaponRanged Weapon)
{
    if (Weapon == None)
    {
        return;
    }
    if (RouteItem(BioItemWeaponRanged(Weapon.m_oItem), Weapon.Instigator))
    {
        Weapon.ReleaseVisualEffect(1);
    }
}
'''
    state = header + restore + '\n\n' + route + '\n' + validation + reconcile
    (OUT / 'WAR_PlayerRouteState.uc').write_text(state)
    (OUT / 'WAR_PlayerRouteState.RouteItem.uc').write_text(route + '\n')
    (OUT / 'state-skeleton.uc').write_text(header[:header.index('public static function')])
    changes = [{'entryname': 'WAR_PlayerRouteState', 'assetupdate': {'assetname': 'WAR_PlayerCode.pcc', 'entryname': 'WAR_PlayerRouteState', 'canmergeasnew': True}},
               {'entryname': 'WAR_PlayerRouteState.RouteItem', 'scriptupdate': {'scriptfilename': 'WAR_PlayerRouteState.RouteItem.uc'}},
               {'entryname': 'Default__BioPlayerController', 'propertyupdates': [{'propertyname': 'CheatClass', 'propertytype': 'ObjectProperty', 'propertyvalue': 'BioCheatManager'}]}]
    anchors = {
        ('BioItemEquippable', 'OnEquip'): ('        OnEquipInternal(oPawn);', "\n        Class'WAR_PlayerRouteState'.static.RouteItem(BioItemWeaponRanged(Self), oPawn);", 'after'),
        ('BioItemEquippable', 'OnUnequip'): ('    if (None != oPawn)', "    Class'WAR_PlayerRouteState'.static.RestoreItem(BioItemWeaponRanged(Self));\n", 'before'),
        ('BioWeaponRanged', 'FireOn'): ('    if (m_bOverheated)', "    Class'WAR_PlayerRouteState'.static.ReconcileWeapon(Self);\n", 'before'),
    }
    hooks = []
    for cls, name in [*anchors, ('BioWeaponRanged', 'FireOff')]:
        source = (ROOT / 'work/reports/lifecycle-scripts' / (cls + '.uc')).read_text(encoding='utf-8-sig')
        original = function(source, name)
        assert 'WAR_' not in original
        updated = original
        if (cls, name) in anchors:
            anchor, insertion, position = anchors[cls, name]
            assert original.count(anchor) == 1
            updated = original.replace(anchor, insertion + anchor if position == 'before' else anchor + insertion)
            assert updated.replace(insertion, '', 1) == original
        filename = cls + '.' + name + '.uc'
        (OUT / filename).write_text(updated + '\n')
        changes.append({'entryname': cls + '.' + name, 'scriptupdate': {'scriptfilename': filename}})
        hooks.append({'target': cls + '.' + name, 'source': str((OUT / filename).relative_to(ROOT)), 'injected': (cls, name) in anchors})
    (OUT / 'PlayerWeaponAudio.json').write_text(json.dumps({'game': 'LE1', 'files': [{'filename': 'SFXGame.pcc', 'changes': changes}]}, indent=2))
    (OUT / 'hooks.json').write_text(json.dumps(hooks, indent=2))
    print('AUTOMATIC_PLAYER_RUNTIME_PREPARED', len(jobs), 'model routes; three hooks; old diagnostic FireOff restored')


if __name__ == '__main__':
    main()
