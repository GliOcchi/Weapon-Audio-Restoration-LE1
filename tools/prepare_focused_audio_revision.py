"""Prepare source-traced Indra pitch and Shuriken per-bullet corrections only."""
from pathlib import Path
import hashlib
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
from refine_player_audio import inspect_media, levels
from render_player_batch import patch_sample_format
from wwise_source_pitch import source_pitches, resample_voice, write_float

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'work/focused-audio-1.1.1'
DECODER = ROOT / 'work/tools/vgmstream-r2168/vgmstream-cli.exe'


def run(args, log):
    result = subprocess.run(list(map(str, args)), capture_output=True, text=True, check=True)
    log.write_text(result.stdout + result.stderr)
    assert 'missing ' not in (result.stdout + result.stderr).lower()


def one_bullet_shuriken(body):
    stack = []
    for line in body.splitlines():
        if not line.strip():
            continue
        match = re.match(r'\s*group = -[LSR](\d+)', line)
        if match:
            size = int(match[1])
            assert len(stack) >= size
            children, stack = stack[-size:], stack[:-size]
            stack.append((line, children))
        else:
            stack.append((line, []))
    assert len(stack) == 1
    line, children = stack[0]
    assert '-L10' in line and len(children) == 10
    # The same tail is scheduled three times (0/100/200 ms), and the same
    # primary layer restarts at 350 ms. The random burst-only branch also has
    # an invalid NaN delay in the generated recipe. Keep the initial voice
    # layers (0/20/60 ms) and one complete environment-tail sequence only.
    assert '##107969747.wem' in children[5][0] and '#p 0.35' in children[5][0]
    assert '#p 0.2' in children[6][0] and '#p nan' in children[7][0]
    assert '#p 0.1' in children[8][0]
    def emit(node):
        text, nodes = node
        return '\n'.join([*(emit(n) for n in nodes), text])
    kept = [children[i] for i in (0, 1, 2, 3, 4, 9)]
    return '\n'.join([*(emit(n) for n in kept), 'group = -L6 #@layer-v']) + '\n'


def main():
    OUT.mkdir(exist_ok=False)
    for name in ('recipes', 'media', 'renders', 'pcm', 'authoring'):
        (OUT / name).mkdir()
    previous = json.loads((ROOT / 'work/player-audio-revision-1.1.0/rendered.json').read_text())
    originals = {j['id']: j for j in json.loads((ROOT / 'work/player-audit-v2/rendered.json').read_text())}
    reference = json.loads((ROOT / 'work/player-audio-revision-1.1.0/level-reference.json').read_text())
    templates = {ext: (TEMPLATE / ('war_avenger.' + ext)).read_bytes() for ext in ('sac', 'icb', 'isb')}
    rows = []
    for model in ('wpn_snpg_mdl', 'wpn_pstc_mdl'):
        job = next(j for j in previous if j['id'] == model)
        source = ROOT / job['recipe']
        full_recipe = (ROOT / originals[model]['recipe']).read_text()
        pitches = source_pitches(ROOT / job['sourceFolder'] / 'parsed.xml', full_recipe)
        body = source.read_text()
        inspect_media(body, source.parent)
        changes = []
        if model == 'wpn_pstc_mdl':
            body = one_bullet_shuriken(body)
            changes.append({'policy': 'Remove explicitly scheduled extra burst voices; retain complete initial layers and one tail.',
                            'removedActionIds': [569129820, 724731998, 568898683, 930905284],
                            'delaysMs': [350, 200, 150, 100], 'sourcePlaySoundOncePerBurst': True,
                            'sourceRoundsPerBurst': 6, 'waveformsCropped': False})
        revised, traces = [], []
        for line in body.splitlines():
            match = re.match(r'^(\s*)(\??)(.+?\.bnk)(\s+#s(\d+).*?##(\d+)\.wem.*)$', line)
            if not match:
                revised.append(line)
                continue
            indent, silent, bank_path, commands, subsong, media = match.groups()
            bank = (source.parent / bank_path).resolve()
            assert hashlib.sha256(bank.read_bytes()).hexdigest().upper() == job['bankSha256'].upper()
            trace = pitches[int(media)]
            name = model + '-' + media
            decoded = OUT / 'media' / (name + '-original.wav')
            media_recipe = OUT / 'recipes' / (name + '-decode.txtp')
            relative_bank = os.path.relpath(bank, media_recipe.parent).replace('\\', '/')
            media_recipe.write_text(relative_bank + ' #s' + subsong + ' #i\n')
            run([DECODER, '-i', '-W', '4', '-o', decoded, media_recipe], decoded.with_suffix('.log'))
            channels, rate, values = read_float(decoded)
            shifted = resample_voice(values, channels, trace['cents'])
            target = OUT / 'media' / (name + '-pitched.wav')
            write_float(target, channels, rate, shifted)
            relative = os.path.relpath(target, OUT / 'recipes').replace('\\', '/')
            # Keep authored layer gain/delay/masking, replacing only the voice
            # waveform with the source-pitched sample at the same mix rate.
            commands = re.sub(r'\s+#s\d+', '', commands, count=1)
            revised.append(indent + silent + relative + commands)
            traces.append({'mediaId': int(media), 'bankSha256': job['bankSha256'], **trace,
                           'sourceFrames': len(values) // channels, 'shiftedFrames': len(shifted) // channels,
                           'sampleRate': rate, 'channels': channels})
        recipe = OUT / 'recipes' / (job['bank'] + '-source-pitch.txtp')
        recipe.write_text('\n'.join(revised) + '\n')
        assert '#p nan' not in recipe.read_text()
        rendered = OUT / 'renders' / (job['bank'] + '-float.wav')
        run([DECODER, '-i', '-W', '4', '-o', rendered, recipe], rendered.with_suffix('.log'))
        channels, rate, values = read_float(rendered)
        before = levels(values, rate, channels)
        ref = reference[job['categories'][0]]
        desired = max(10 ** (3 / 20), ref['attackRms50ms'] / before['attackRms50ms'])
        gain = min(desired, 10 ** (12 / 20), 10 ** (-1 / 20) / before['peak'])
        quantized = [round(v * gain * 32768) for v in values]
        assert all(-32768 <= q <= 32767 for q in quantized)
        pcm = struct.pack('<' + str(len(quantized)) + 'h', *quantized)
        target = OUT / 'pcm' / (job['bank'] + '.wav')
        with wave.open(str(target), 'wb') as wav:
            wav.setparams((channels, 2, rate, 0, 'NONE', 'not compressed'))
            wav.writeframes(pcm)
        event = {'bank': job['bank'], 'event': job['eventName'], 'audio': str(target)}
        frames = len(values) // channels
        for extension, raw in templates.items():
            derived = transform(raw, event, extension, pcm, int(frames * 1000 / rate))
            (OUT / 'authoring' / (job['bank'] + '.' + extension)).write_bytes(patch_sample_format(derived, rate, channels))
        rows.append({**job, 'recipe': str(recipe.relative_to(ROOT)), 'measurement': measure_float_wave(rendered),
                     'wav': str(target.relative_to(ROOT)), 'frames': frames, 'rate': rate, 'channels': channels,
                     'gainDb': 20 * math.log10(gain), 'preGainLevel': before, 'outputPeak': before['peak'] * gain,
                     'sourcePitchTraces': traces, 'focusedChanges': changes,
                     'limits': 'Authored static voice pitch and per-bullet adaptation only; live DSP/reverb/random variation and auditory equivalence remain unverified.'})
        print('SOURCE_PITCH_PREPARED', model, frames, 'frames;', len(traces), 'traced media voices', flush=True)
    (OUT / 'rendered.json').write_text(json.dumps(rows, indent=2))


if __name__ == '__main__':
    main()
