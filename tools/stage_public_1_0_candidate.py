"""Stage public-version 1.0 as a private candidate, preserving trial archives."""
from pathlib import Path
import json
import shutil

ROOT = Path(__file__).resolve().parents[1]


def main():
    out = ROOT / 'work/player-package-1.0-razer-dry-r1'
    out.mkdir(exist_ok=False)
    cooked = out / 'DLC_MOD_WAR_ItemRouteCheck/CookedPCConsole'
    cooked.mkdir(parents=True)
    base = ROOT / 'work/player-release-1.0-razer-dry-r1'
    previous = ROOT / 'work/player-full-package-1.1.1'
    for name in ('WAR_PlayerAudio.pcc', 'WAR_PlayerRouting.pcc'):
        shutil.copy2(base / name, cooked / name)
    (out / 'MergeMods').mkdir()
    shutil.copy2(previous / 'MergeMods/PlayerWeaponAudio.m3m', out / 'MergeMods/PlayerWeaponAudio.m3m')
    shutil.copy2(previous / 'DLC_MOD_WAR_ItemRouteCheck/AutoLoad.ini', out / 'DLC_MOD_WAR_ItemRouteCheck/AutoLoad.ini')
    desc = (previous / 'moddesc.ini').read_text()
    desc = desc.replace('modver = 1.1.1', 'modver = 1.0')
    desc = desc.replace('modname = Weapon Audio Restoration - AWM Full (Player)', 'modname = LE1 Weapon Audio Restoration - AWM Full')
    desc = '\n'.join('moddesc = Model-based player firing audio for AWM 2.4 Full. Covers 37 weapon models and retains LE1 combat mechanics. Includes the requested dry Razer mix. Full mode only; NPC audio is outside this version.' if line.startswith('moddesc = ') else line for line in desc.splitlines()) + '\n'
    (out / 'moddesc.ini').write_text(desc)
    (out / 'README.md').write_text('''# LE1 Weapon Audio Restoration - AWM Full 1.0

Private release candidate. Public version numbering is 1.0. This archive is supplied for the user's Razer listening test and preparation of the Nexus release; it has not been published or certified for arbitrary AWM setups. Preserve the existing test archives. Do not redistribute before the release checks in the Nexus kit are complete.

## Audio

37 player weapon model routes, automatic activation, original LE1 stats/cadence/heat/appearance retained. The Razer/Shuriken now excludes its separate environment/background layer. Its four retained firing/detail voices, gain and timing are preserved; there is no arbitrary cut through the combined shot. The other 36 model sounds, routing metadata and scripts are unchanged from the preceding tested candidate. NPC audio remains outside scope. No probes or console commands are needed.

## Install for this test

Close LE1, import this archive in ME3Tweaks Mod Manager, and apply after the checked AWM Full setup. It replaces the existing private experiment in the same DLC slot. The displayed public version is deliberately 1.0. A newer-looking internal trial number is not a reason to reinstall an older trial over this candidate.

Test the Razer with single shots and bursts, then release the trigger and listen for the background boom. This candidate needs listening approval. No repeat all-roster test is required for this one-wave change.

## Compatibility

The captured personal Full setup has 16 appearance variants per category. Reproduced stock AWM Full has 15; general public compatibility still needs a rebase/validation. Keep this limitation visible in the author checklist. Matching source IDs, structural conversion checks and route logs do not establish identical live ME3 sound. Full only; Lite is unsupported.

## Removal

Close LE1. Remove DLC_MOD_WAR_ItemRouteCheck and restore/reapply the normal setup's SFXGame.pcc using the known-good ME3Tweaks backup. Removing only the DLC leaves script references. Preserve backups and saves.

## Credits

Knighthawk1895 for Advanced Weapon Models; Kinkojiro and the EGM team for the Gladius model used by AWM; BioWare/EA for original weapons/audio; ME3Tweaks/Legendary Explorer and wwiser/vgmstream contributors for tools. These credits do not grant blanket redistribution permission. Source and distribution notes are in the Nexus kit's private author folder.
''')
    (out / 'VALIDATION.md').write_text('''# Validation - public version 1.0, dry Razer candidate

Only the Razer/Shuriken SoundNodeWave differs from the preceding candidate. Thirty-six other model sounds, all routing metadata and the merge are byte-identical. All 37 saved embedded pairs are checked against the selected validated inputs. Audio package: 111 exports; routing metadata: 481 exports, preserving 64 personal-stack variants.

The separate environment sequence containing source media 147852379 is removed completely, including its 75 ms delay. The retained voices 107969747, 119256763, 963049796 and 62714947 keep their previously prepared waveform bytes, gain commands and delays. The complete dry mixture lasts about 0.357 seconds instead of the previous approximately two-second mixture. This is a user-requested dry adaptation; source room ambience is intentionally excluded.

One changed sample was compiled at ISACT quality 1, zero errors/warnings. Exact input PCM, rate/channels/frames, paired-bank roundtrip, embedded compressed payload and float no-clipping checks pass. Decoded SNR is approximately 37.70 dB. These checks do not establish listening approval.

Routing/scripts reuse the prior native clean/proof/player fixture tests and strict current-target reapplication (zero changed/added exports, no reference issues). The new package's descriptor/archive import is separately checked. No game file was modified by staging or packaging.

This remains a private release candidate. Stock-Full compatibility, final listening and source-distribution readiness must be completed before public upload. No universal compatibility or exact ME3 DSP/reverb/random equivalence is claimed.
''')
    mapping = json.loads((previous / 'MAPPING.json').read_text())
    mapping.update(version='1.0', candidateRevision='razer-dry-r1', focusedModels=['wpn_pstc_mdl'],
                   unchangedModels=36, sourceAudit='docs/RAZER_DRY_RELEASE.md',
                   omittedEnvironmentMedia=147852379, published=False)
    (out / 'MAPPING.json').write_text(json.dumps(mapping, indent=2))
    print(out)


if __name__ == '__main__':
    main()
