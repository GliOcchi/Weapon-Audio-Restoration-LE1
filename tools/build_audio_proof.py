"""Stage a private two-model audio proof, without installing or publishing it."""
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'work/audio-proof-package-0.4.0'


def main():
    OUT.mkdir(exist_ok=False)
    cooked = OUT / 'DLC_MOD_WAR_ItemRouteCheck/CookedPCConsole'
    cooked.mkdir(parents=True)
    for name in ('WAR_AudioRouting.pcc', 'WAR_ModelAudio.pcc'):
        shutil.copy2(ROOT / 'work/audio-proof-v2' / name, cooked / name)
    merges = OUT / 'MergeMods'
    merges.mkdir()
    for source, name in [('item-route-check', 'ItemRouteCheck.m3m'), ('live-route-package', 'LiveRouteCheck.m3m')]:
        shutil.copy2(ROOT / 'work' / source / 'MergeMods' / name, merges / name)
    (OUT / 'DLC_MOD_WAR_ItemRouteCheck/AutoLoad.ini').write_text('''[Packages]
GlobalPackage1 = WAR_ModelAudio
GlobalPackage2 = WAR_AudioRouting

[ME1DLCMOUNT]
ModName = AWM Full Weapon Audio Proof
ModMount = 19871
''')
    (OUT / 'moddesc.ini').write_text('''[ModManager]
cmmver = 9

[ModInfo]
game = LE1
modname = AWM Full Weapon Audio Proof (Private Test)
moddesc = Personal two-model audio experiment for the verified AWM 2.4 Full stack. Includes the earlier routing diagnostics. Enable with AWARLiveOn. Generic player Avenger and Crossfire/Mattock only; special ammo retains original cues. Offline validated, not yet tested audibly in LE1. Local use only; do not redistribute.
modver = 0.4.0
moddev = Local project
requireddlc = DLC_MOD_AdvancedWeaponModels

[BASEGAME]
moddir = .
mergemods = ItemRouteCheck.m3m;LiveRouteCheck.m3m

[CUSTOMDLC]
sourcedirs = DLC_MOD_WAR_ItemRouteCheck
destdirs = DLC_MOD_WAR_ItemRouteCheck
''')
    (OUT / 'README.md').write_text('''# Private Weapon Audio Proof 0.4.0

Personal local test only. Contains derived commercial source audio; do not publish or redistribute.

Requires the verified AWM 2.4 Full merged appearance (16 variants) and an unchanged supported script baseline. The agent checks the actual installation before recommending this build. The package includes the 0.2.1 scratch and 0.3.0 live routing code: do not reinstall those older packages after this one.

Close LE1 and install this package through ME3Tweaks after the normal mod stack. It updates the diagnostic DLC and applies the two existing merge mods in order. It changes SFXGame scripts through the same previously tested route; retain your existing game backup. Debug Logger is useful for evidence and is not bundled.

Load a save with Avenger (Elkoss 326 / ASLa) and Crossfire (Armax 324 / ASLd). Use ordinary ammo, without a special ammo upgrade. Enter AWARLiveStatus, then AWARLiveOn. Fire a short shot and a short held burst with each weapon; switch between them. Check whether the two sounds differ and whether tails/overlap/volume are acceptable. Enter AWARLiveOff and fire once more: original audio should return. Close LE1 so the logger is available for inspection. No save or persistence test is needed for this first audio gate.

Removal: first enter AWARLiveOff if running, then close the game. To remove only the audio experiment while keeping the old diagnostics, reinstall Item Route Check 0.2.1 (original metadata), then Live Route Check 0.3.0; remove only WAR_ModelAudio.pcc from this diagnostic DLC if retained. To remove all diagnostics, remove the diagnostic DLC and restore SFXGame through Mod Manager using the known-good backup. Do not delete unrelated DLC.

The installed game was not modified by the build. The four alternative source cases are not included. NPC firing and all special-ammo audio are outside this first sound test.
''')
    (OUT / 'VALIDATION.md').write_text('''# Offline validation boundary

- Two new unique cue/wave names and distinct bank/event titles, backed by separately authored/compiled ISACT pairs. Distinct bank namespaces retain local prototype resource indexes; no global index allocation or runtime collision-free claim is made.
- LegendaryExplorerCore parses, serializes and reparses both embedded pairs. Saved package has exactly six exports: two SoundCue, two SoundNodeAttenuation and two SoundNodeWave.
- Original cue attenuation, GUNS group and volume multiplier 0.55 retained. Cue pitch is 1.0 to preserve reconstructed source pitch. Stereo source retained; perceived spatialization and loudness remain runtime questions.
- Metadata retains 27 exports; only WAR_Avenger_Muzzle_0 and WAR_Mattock_Muzzle_0 change their oSoundCue. Ten other private muzzle templates, both appearances and route table remain unchanged.
- Source PCM matches prepared inputs; compressed outputs decode at exact expected frames, 48 kHz stereo. Generic bank defaults only. Event has one track, 100% chance and no loop.
- No new gameplay code: merge payloads are unchanged copies of prior diagnostics. New package import and local fixture installation checks are recorded separately.
- This is a runtime candidate, not a verified audio restoration. Actual loading, engine identity isolation, audible equivalence, overlap/tails, spatialization and level need in-game confirmation. Source randomization/environment semantics remain unresolved.
''')
    print(OUT)


if __name__ == '__main__':
    main()
