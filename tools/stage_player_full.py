"""Stage the complete local player build; never install or publish it."""
from pathlib import Path
import json
import shutil

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'work/player-full'
OUT = ROOT / 'work/player-full-package-1.0.0'


def main():
    OUT.mkdir(exist_ok=False)
    cooked = OUT / 'DLC_MOD_WAR_ItemRouteCheck/CookedPCConsole'
    cooked.mkdir(parents=True)
    for name in ('WAR_PlayerAudio.pcc', 'WAR_PlayerRouting.pcc'):
        shutil.copy2(BASE / name, cooked / name)
    (OUT / 'MergeMods').mkdir()
    shutil.copy2(BASE / 'runtime/PlayerWeaponAudio.m3m', OUT / 'MergeMods/PlayerWeaponAudio.m3m')
    (OUT / 'DLC_MOD_WAR_ItemRouteCheck/AutoLoad.ini').write_text('''[Packages]
GlobalPackage1 = WAR_PlayerAudio
GlobalPackage2 = WAR_PlayerRouting

[ME1DLCMOUNT]
ModName = Weapon Audio Restoration - AWM Full Player
ModMount = 19871
''')
    (OUT / 'moddesc.ini').write_text('''[ModManager]
cmmver = 9

[ModInfo]
game = LE1
modname = Weapon Audio Restoration - AWM Full (Player)
moddesc = Model-specific player weapon firing audio for AWM 2.4 Full. Automatic activation, 36 LE3 model sound sets across assault rifles, pistols, shotguns and sniper rifles, including special-ammo muzzle variants. Custom Gladius retains existing audio. NPC audio, visual effects, weapon stats and handling are preserved. Personal local build; do not redistribute.
modver = 1.0.0
moddev = Local project
requireddlc = DLC_MOD_AdvancedWeaponModels

[BASEGAME]
moddir = .
mergemods = PlayerWeaponAudio.m3m

[CUSTOMDLC]
sourcedirs = DLC_MOD_WAR_ItemRouteCheck
destdirs = DLC_MOD_WAR_ItemRouteCheck
''')
    (OUT / 'README.md').write_text('''# Weapon Audio Restoration — AWM Full Player 1.0.0

Private local build. Do not redistribute derived commercial audio or third-party metadata. Requires AWM 2.4 Full, not Lite. Applies the actual model's firing sound to the human-controlled player only. Squad and enemy NPCs are excluded. No console activation is needed.

Coverage: all four normal player weapon categories, 36 mapped LE3 model audio sets, including their special-ammo muzzle templates. The EGM M-57 Gladius/Spectre custom model has no identified authentic LE2/LE3 sound and deliberately retains its existing audio. Extra manufacturers sharing a mapped model use that model's audio. No stats, heat/cooldown, fire rates, meshes, material variants, animations or VFX properties change. Source charge/automatic weapon sound identity is rendered into LE1 per-shot playback; LE1 mechanics remain authoritative. Existing special-ammo firing timbres are replaced with model-specific fire; impact/explosion sounds and visual effects remain intact.

## Install/update

Close LE1. Check the actual target with the project's check_player_full_baseline.py before installation, especially after changing the mod stack. Import the 1.0.0 archive in ME3Tweaks and apply after AWM Full and other normal mods. This one package replaces the old private 0.2–0.4 experiment in the same DLC slot. It replaces its AutoLoad configuration and restores the stock cheat selector/FireOff body while adding automatic player routing. Old diagnostic classes/files can remain as unreferenced residue; do not reinstall old diagnostic versions afterward. The build does not modify the installed game until the user applies it.

## Minimal first full-roster runtime check

Load an existing save. No AWAR command is needed. Test one rifle, pistol, shotgun and sniper, switching between them; include a special-ammo upgrade. Confirm model-correct firing, acceptable volume/tails and normal heat/VFX. Observe a squadmate/enemy if convenient; they should retain their current sounds. Close LE1 and tell the agent to inspect DebugLogger.log. WARP route/restore lines identify the automatic routing; no per-shot debug spam is added. No new save or repeat persistence cycle is required for this first expanded build.

## Removal

Close LE1. Remove only DLC_MOD_WAR_ItemRouteCheck and restore SFXGame.pcc with ME3Tweaks using the known-good backup for the normal mod stack (or reinstall that stack's SFXGame changes). Removing the DLC alone leaves script references behind and is insufficient. To return to the proven 0.4.0 experiment, install its preserved package after restoring the compatible script baseline. Preserve backups and saves.

## Validation boundary

The Avenger/Mattock 0.4.0 predecessor was user-confirmed in LE1. This expanded automatic 36-model build has offline batch, reference, source/variant preservation, script and native installation checks. It still requires its first expanded runtime check. No claim is made that every source environment/random/RTPC case or every weapon has been heard in game. See VALIDATION.md and the project docs.
''')
    (OUT / 'VALIDATION.md').write_text('''# Player Full validation

- Exactly 36 independent bank/event/wave identities, all compiled together in one ISACT invocation with integer quality 1, zero errors/warnings. All decode at expected rates/channels/frame counts; exact source PCM and embedded Ogg checks pass. One source required 0.711 dB attenuation to retain 1 dB PCM headroom; no automatic boosts.
- 108 audio exports and 468 isolated appearance/VFX/template exports. No mesh, texture or animation payloads are included. External AWM/game references are retained. No original source export was changed during generation.
- Automatic route matches both the category's original appearance and actual mesh. Per-item transient duplication uses the previously proven native duplicator. NPC/handoff paths restore the item's original appearance; there is no polling, global NPC asset replacement or cheat-manager dependency.
- Three gameplay hooks: after native equip, before unequip and before FireOn native firing. All original statements are retained. FireOff is restored unchanged from the pre-diagnostic baseline; original InitializeWeapon and other existing exports are preserved. The old diagnostic cheat selector is reset only within the checked known baseline.
- Declared bank-default switch recipes are used; deterministic random selections are documented. Live LE3 equivalence, environment response, random variation and perceived spatialization/level are not certified by decoding checks.
- The custom EGM Gladius retains its original sound; invisible and geth/NPC-only appearances are excluded. Three recooked source identities are supported by matching mesh/material identifiers and source weapon ownership; geometry differences are explicitly retained in the evidence.
- Installation and runtime are separate states. The package includes no ASIs or external tools and is not automatically installed or published.
''')
    mapping = json.loads((BASE / 'roster.json').read_text())
    material_evidence = json.loads((ROOT / 'work/reports/player-model-identity-materials.json').read_text())
    supported = {r['model'] for r in material_evidence}
    for job in mapping['jobs']:
        if job['mesh'] in supported:
            job['identityEvidence'] = 'matching mesh/material identifiers and source weapon ownership; edited geometry differs'
    (OUT / 'MAPPING.json').write_text(json.dumps({'jobs': [{k:j[k] for k in ('mesh','bank','event','categories','identityEvidence')} for j in mapping['jobs']],
                                                 'retained': mapping['retained'], 'npcExcluded': True}, indent=2))
    print(OUT)


if __name__ == '__main__':
    main()
