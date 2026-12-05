"""Stage the reviewed private 1.1 player build in a fresh local directory."""
from pathlib import Path
import json
import shutil

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'work/player-audio-revision-1.1.0'
OUT = ROOT / 'work/player-full-package-1.1.0'


def main():
    jobs = json.loads((BASE / 'rendered.json').read_text())
    assert len(jobs) == 37 and len({j['bank'] for j in jobs}) == 37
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
moddesc = Revised model-specific player firing audio for AWM 2.4 Full. 37 model routes, including EGM Gladius/HMWA. Corrected source timing, per-shot burst adaptation, Typhoon dry shot and individual levels. Player only; NPCs remain deferred. Private local test candidate; do not redistribute.
modver = 1.1.0
moddev = Local project
requireddlc = DLC_MOD_AdvancedWeaponModels

[BASEGAME]
moddir = .
mergemods = PlayerWeaponAudio.m3m

[CUSTOMDLC]
sourcedirs = DLC_MOD_WAR_ItemRouteCheck
destdirs = DLC_MOD_WAR_ItemRouteCheck
''')
    (OUT / 'README.md').write_text('''# Weapon Audio Restoration — AWM Full Player 1.1.0

Private local test candidate. Do not redistribute derived commercial audio or third-party assets. Requires AWM 2.4 Full and the complete checked appearance baseline. Lite is unsupported. Applies automatically to the human-controlled player. Squad and enemy NPC audio remains outside scope.

## Changes

37 player model routes: 11 assault, 9 pistol/SMG, 9 shotgun, 8 sniper. HMWA/ASLz now uses the firing source explicitly assigned by the supplied EGM Gladius package. That bank is byte-identical to the mapped Argus bank; EGM does not supply a unique Gladius firing bank here.

Corrected a reconstruction-tool defect that replaced authored silence durations with one second. Adapted Argus, Shuriken, Tempest and EGM Gladius to one complete source iteration per LE1 bullet. Typhoon combines an original dry shot from its start event with the fire-event environment tail. Natural sample tails are not truncated. Individual gain changes use measured category references and retain PCM headroom; decoded compressed samples are also checked for overshoot. These source-traced changes still require in-game listening confirmation.

Original LE1 stats, fire rate/ramp, heat, models, materials, animations, mechanical/reload events, VFX and projectile impact/explosion audio remain intact. All private special-ammo muzzle cues use the corresponding model firing sound. Source charge/motor/stop mechanics are not imported into LE1.

## Installation

The latest read-only actual-target preflight passes: AWM 2.4 Full table, four complete appearances with 16 variants each, stock weapon-script profile and stock cheat selector. Earlier the user restored the game; the latest files show the Full stack present again. This approval applies to the checked files only. Recheck after restoring or changing the stack. Stock AWM Full has 15 variants per category and needs a separate rebase/preflight; a mismatch safely skips routing.

Close LE1. After preflight passes, import this archive in ME3Tweaks and install after the normal stack. It replaces the private experiment in the same DLC_MOD_WAR_ItemRouteCheck slot, restores the stock cheat selector/FireOff where applicable, and enables three automatic player hooks. No console activation is needed. Do not reinstall old diagnostic packages afterward.

## Listening check

Test HMWA, Breaker, Diamond Back (hold fire through its ramp), Python, Tornado, Cobra and Razer, with single shots and bursts. Check aftersounds and level, switch to another weapon and back, and check one special-ammo upgrade. Close LE1 afterward for local log inspection. A route log proves selection, not auditory fidelity. The previously successful Avenger persistence cycle need not be repeated for this revision alone.

## Removal

Close LE1. Remove only DLC_MOD_WAR_ItemRouteCheck and restore/reapply the normal stack's SFXGame.pcc using ME3Tweaks and the known-good backup. Removing the DLC alone leaves script references. Preserve backups and saves.

## Status

Built and checked offline; not installed or heard in game by the agent. Version 1.0.0-r1 failed expanded user listening tests and is preserved as evidence. The earlier two-model 0.4.0-r1 remains the user-confirmed playback baseline. Live ME3 environment/RTPC/random equivalence and final listening approval remain pending. See VALIDATION.md.
''')
    (OUT / 'VALIDATION.md').write_text('''# Validation boundary — 1.1.0

37 independent bank/event/wave identities; one ISACT batch at quality 1, zero errors/warnings. Exact authored PCM, rate/channel/frame counts, paired-bank roundtrips and embedded compressed payloads are checked. Decoder float output must contain no sample above unity. These checks establish conversion integrity, not audible equivalence.

111 sound exports and 481 routing exports. The routing package contains 37 complete category appearances and 222 each of VFX appearances/muzzle templates. All 64 captured appearance variants are retained, with only the necessary private references changed. No mesh, animation or texture payloads ship. Generated package references and full property boundaries are checked.

One transient player-state class and three gameplay hooks; every original function statement is preserved. InitializeWeapon remains untouched. Human control, BioPlayerController and current-pawn filtering exclude NPCs. Clean and prior-player upgrade fixtures are checked with native Mod Manager merging and exact export boundaries before delivery. See project reports for actual results.

Source timing uses the preserved wwiser build with one isolated silence-plugin membership fix. All recipe bank/subsong/media identities are checked. Argus/Tempest/Shuriken/Gladius use a single source iteration per LE1 bullet; Typhoon uses one source dry shot from its start event plus its normal fire tail. No arbitrary sample trimming. Gains are approximate transient matching with a -1 dBFS PCM sample-peak ceiling, not perceptual loudness certification.

Source model evidence retains geometry-supported matches and the three documented recooked identifier/material matches. Gladius comes from the user-supplied EGM package; its player bank exactly matches the mapped Argus bank. The Crusader reference-video link is recorded in project docs but its audio was unavailable for direct comparison.

The latest read-only actual-target preflight passes the AWM Full table, all four complete captured appearances, stock hook profile and stock cheat selector. This supersedes the earlier missing-mod state after the user restore. No game files were written by this build; installation and in-game listening remain separate. Recheck if the stack changes. NPC work remains deferred. Private local use only.
''')
    mapping = {'version': '1.1.0', 'jobs': [{k: j[k] for k in ('mesh', 'bank', 'event', 'categories', 'identityEvidence')} for j in jobs],
               'retained': [], 'npcExcluded': True, 'auditoryApproval': False,
               'sourceAudit': 'docs/AUDIO_FIDELITY_AUDIT.md', 'capturedVariantsPerCategory': 16}
    (OUT / 'MAPPING.json').write_text(json.dumps(mapping, indent=2))
    print(OUT)


if __name__ == '__main__':
    main()
