"""Remove only Shuriken's identified room-tail layer for public-version 1.0 testing."""
from pathlib import Path
import json
import math
import os
import re
import struct
import subprocess
import wave

from derive_isact_jobs import transform, TEMPLATE
from prepare_isact_inputs import read_float
from prepare_source_events import measure_float_wave
from refine_player_audio import levels
from render_player_batch import patch_sample_format

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'work/razer-dry-release-1.0-r1'


def main():
    OUT.mkdir(exist_ok=False)
    for folder in ('recipes', 'renders', 'pcm', 'authoring'):
        (OUT / folder).mkdir()
    jobs = json.loads((ROOT / 'work/player-audio-revision-1.1.1/rendered.json').read_text())
    job = next(j for j in jobs if j['id'] == 'wpn_pstc_mdl')
    original = ROOT / job['recipe']
    lines = original.read_text().splitlines()
    tail = next(i for i, line in enumerate(lines) if '##147852379.wem' in line)
    assert '#B 0.075' in lines[tail - 1] and lines[tail + 1].strip() == 'group = -S2'
    assert lines[-1] == 'group = -L6 #@layer-v'
    revised = [line for i, line in enumerate(lines) if i not in (tail - 1, tail, tail + 1)]
    revised[-1] = 'group = -L5 #@layer-v'
    # Preserve the exact retained decoded/pitched voices, commands, gains and
    # delays. Only rebase their paths for this fresh recipe directory.
    for index, line in enumerate(revised):
        match = re.match(r'^(\s*)(.+?\.wav)(\s+#.*)$', line)
        if match:
            voice = (original.parent / match[2]).resolve()
            relative = os.path.relpath(voice, OUT / 'recipes').replace('\\', '/')
            revised[index] = match[1] + relative + match[3]
    text = '\n'.join(revised) + '\n'
    assert '147852379' not in text
    for media in ('107969747', '119256763', '963049796', '62714947'):
        assert text.count('##' + media + '.wem') == 1
    recipe = OUT / 'recipes/warp_pstc-dry.txtp'
    recipe.write_text(text)
    output = OUT / 'renders/warp_pstc-float.wav'
    result = subprocess.run([str(ROOT / 'work/tools/vgmstream-r2168/vgmstream-cli.exe'), '-i', '-W', '4', '-o', str(output), str(recipe)],
                            capture_output=True, text=True, check=True)
    output.with_suffix('.log').write_text(result.stdout + result.stderr)
    channels, rate, values = read_float(output)
    assert all(math.isfinite(v) for v in values)
    gain = min(10 ** (job['gainDb'] / 20), 10 ** (-1 / 20) / max(map(abs, values)))
    quantized = [round(value * gain * 32768) for value in values]
    assert all(-32768 <= value <= 32767 for value in quantized)
    pcm = struct.pack('<' + str(len(quantized)) + 'h', *quantized)
    target = OUT / 'pcm/warp_pstc.wav'
    with wave.open(str(target), 'wb') as wav:
        wav.setparams((channels, 2, rate, 0, 'NONE', 'not compressed'))
        wav.writeframes(pcm)
    frames = len(values) // channels
    event = {'bank': job['bank'], 'event': job['eventName'], 'audio': str(target)}
    for extension in ('sac', 'icb', 'isb'):
        raw = (TEMPLATE / ('war_avenger.' + extension)).read_bytes()
        derived = transform(raw, event, extension, pcm, int(frames * 1000 / rate))
        (OUT / 'authoring' / (job['bank'] + '.' + extension)).write_bytes(patch_sample_format(derived, rate, channels))
    revised_job = {**job, 'recipe': str(recipe.relative_to(ROOT)), 'measurement': measure_float_wave(output),
                   'wav': str(target.relative_to(ROOT)), 'rate': rate, 'channels': channels, 'frames': frames,
                   'gainDb': 20 * math.log10(gain), 'preGainLevel': levels(values, rate, channels),
                   'outputPeak': max(map(abs, values)) * gain,
                   'publicVersion': '1.0', 'candidateRevision': 'razer-dry-r1',
                   'backgroundRemoved': {'mediaId': 147852379, 'sourceSoundNode': 724808361,
                                         'sequenceDelaySeconds': 0.075, 'wholeLayerRemoved': True,
                                         'retainedMedia': [107969747, 119256763, 963049796, 62714947],
                                         'retainedVoiceWaveformsExact': True, 'retainedGainsDelaysExact': True},
                   'limits': 'Dry per-bullet mix requested by user; source ambience deliberately omitted. Not in-game auditory approval.'}
    (OUT / 'rendered.json').write_text(json.dumps([revised_job], indent=2))
    print('RAZER_BACKGROUND_LAYER_REMOVED', frames, 'frames;', round(frames / rate, 3), 'seconds')


if __name__ == '__main__':
    main()
