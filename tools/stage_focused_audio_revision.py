"""Stage private 1.1.1 using the unchanged, validated 1.1 routing/scripts."""
from pathlib import Path
import json
import shutil

ROOT = Path(__file__).resolve().parents[1]


def main():
    source = ROOT / 'work/player-full-package-1.1.0'
    target = ROOT / 'work/player-full-package-1.1.1'
    shutil.copytree(source, target)
    audio = ROOT / 'work/player-audio-revision-1.1.1/WAR_PlayerAudio.pcc'
    shutil.copy2(audio, target / 'DLC_MOD_WAR_ItemRouteCheck/CookedPCConsole/WAR_PlayerAudio.pcc')
    desc = target / 'moddesc.ini'
    text = desc.read_text().replace('modver = 1.1.0', 'modver = 1.1.1')
    text = text.replace('Corrected source timing, per-shot burst adaptation, Typhoon dry shot and individual levels.',
                        'Includes authored static layer pitch for Indra and a focused Shuriken/Razer per-bullet correction. Other 35 model sounds and routing/scripts match 1.1.0.')
    desc.write_text(text)
    readme = target / 'README.md'
    text = readme.read_text().replace('Player 1.1.0', 'Player 1.1.1', 1)
    marker = '## Changes\n'
    patch = '''## Focused changes from 1.1.0

Only Indra/Python and Shuriken/Razer waveforms differ. All other 35 model sounds, including Black Widow, are byte-identical. The routing metadata and merge scripts are identical to 1.1.0, reusing its three native fixture validations.

The reconstruction tool read static Wwise Pitch but never applied it. Indra now applies the actual per-voice values from the selected source nodes and their parents: +73, +404 (masked), -227, +1592, -2147 and +1945 cents; its environment voice remains at zero static pitch. This restores the strongly lowered body layer while respecting the differently raised layers. It does not lower the entire mixed shot by ear. Source random offsets and live filters/reverb remain unimplemented.

Shuriken's source plays one audio event for a six-round burst. The previous adaptation still included explicitly scheduled 100/200 ms extra tails, a 350 ms restart of the same primary layer and a random burst branch with an invalid generated NaN delay. These branches are removed for native LE1 per-bullet playback. Complete initial layers (0/20/60 ms) and one complete environment tail remain; source static pitch is applied to those retained voices. No waveform tail is cropped. Listening must confirm whether any reported aftersound remains.

The source-pitch resampler passed duration, known-frequency, anti-alias and stereo tests; both new pairs compiled together at quality 1 with zero errors/warnings. Both pass exact input PCM, dimensions, embedded payload/roundtrip and float headroom checks. This verifies implementation/conversion, not matching a video or live ME3 playback. The supplied videos could not be fetched for direct audio comparison.

## Changes inherited from 1.1.0
'''
    assert marker in text
    text = text.replace(marker, patch, 1)
    old = 'Test HMWA, Breaker, Diamond Back (hold fire through its ramp), Python, Tornado, Cobra and Razer, with single shots and bursts. Check aftersounds and level, switch to another weapon and back, and check one special-ammo upgrade.'
    text = text.replace(old, 'For this focused update, test Python/Indra tone and Razer/Shuriken single shots and bursts, including the period after releasing fire. Switch away and back. The other model sounds are unchanged.')
    text = text.replace('stock weapon-script profile and stock cheat selector', 'verified installed player-1.1 script profile and stock cheat selector')
    current_validation = '\nCurrent-target validation for 1.1.1 also reapplied the unchanged merge to a local copy of the installed SFXGame: zero existing exports changed, zero exports added, no reference issues. Its exact observed hook hashes are recorded as a separately verified profile; unknown profiles remain rejected.\n'
    readme.write_text(text + current_validation)
    validation = target / 'VALIDATION.md'
    text = validation.read_text().replace('boundary — 1.1.0', 'boundary — 1.1.1', 1)
    text = text.replace('37 independent bank/event/wave identities; one ISACT batch at quality 1, zero errors/warnings.',
                        '37 independent bank/event/wave identities. 35 validated pairs are reused byte-for-byte from 1.1.0; only Indra and Shuriken were rebuilt together in one quality-1 ISACT batch, zero errors/warnings. The prior 37-case batch evidence remains preserved.')
    text += '''
Focused 1.1.1 checks: saved sound-package diff permits exactly two existing SoundNodeWave exports to differ, with zero additions. All 35 other cues/waves/attenuation nodes remain exact. Routing metadata and merge archive remain byte-identical to 1.1.0. All 37 saved embedded compressed payloads match their selected validated pairs. Authored static voice pitch uses source-node/parent traces; source random pitch, filter curves, effect buses and environmental reverb remain unverified. Black Widow is unchanged at the user's direction. The log confirms 1.1.0 Razer/Black Widow routing but contains no Indra route in that session. A pre-route ambient BioAudioVolume.Touch timer error is preserved separately, without causal attribution to weapon timbre.
'''
    text = text.replace('stock hook profile and stock cheat selector', 'verified installed player-1.1 hook profile and stock cheat selector')
    validation.write_text(text + current_validation)
    mapping = target / 'MAPPING.json'
    data = json.loads(mapping.read_text())
    data.update(version='1.1.1', focusedModels=['wpn_snpg_mdl', 'wpn_pstc_mdl'],
                unchangedModels=35, blackWidowUnchanged=True, sourceAudit='docs/FOCUSED_AUDIO_REVIEW.md')
    mapping.write_text(json.dumps(data, indent=2))
    print(target)


if __name__ == '__main__':
    main()
