"""Align Phalanx's existing attack layers and bring out Carnifex's low body."""
import argparse
import array
import json
import math
import os
from pathlib import Path
import re
import wave

from audit_player_attack import ROOT, lowpass, measure, read_pcm
from prepare_attack_revision import envelope
from prepare_audio_fidelity_revision import DECODER, TEMPLATE, patch_sample_format, run, transform
from prepare_isact_inputs import read_float
from wwise_source_pitch import write_float

Fidelity = ROOT / 'work/audio-fidelity-20261118'
PREVIOUS = ROOT / 'work/attack-review/candidate-r2'


def zero_phase(values, rate, cutoff):
    return lowpass(lowpass(values, rate, cutoff)[::-1], rate, cutoff)[::-1]


def band(values, rate, low, high):
    return [x - y for x, y in zip(zero_phase(values, rate, high), zero_phase(values, rate, low))]


def bass_rms(values, rate, channels, start_ms, end_ms):
    start, end = (round(t * rate / 1000) for t in (start_ms, end_ms))
    filtered = (band(values[c:(end + rate // 25) * channels:channels], rate, 55, 320)
                for c in range(channels))
    energy = sum(sum(x*x for x in voice[start:end]) for voice in filtered) / (channels * (end-start))
    return round(10 * math.log10(max(energy, 1e-12)), 2)


def carnifex(channels, rate, previous):
    frames = round(.170 * rate)
    extended = frames + rate // 20
    low = [band(previous[c:extended * channels:channels], rate, 55, 320) for c in range(channels)]
    result = previous.copy()
    for i in range(frames):
        amount = .65 * envelope(i, rate, 72, 170)
        for c in range(channels):
            result[i * channels + c] += low[c][i] * amount
    # Reduce gain around the boosted peaks with a smooth envelope and keep
    # the rest of the shot at its previous level.
    block = rate // 1000
    count = math.ceil(frames / block)
    ceiling = 10 ** (-1 / 20)
    required = []
    for i in range(count):
        peak = max(map(abs, result[i * block * channels:(i + 1) * block * channels]))
        required.append(max(0., 20 * math.log10(max(peak, ceiling) / ceiling)))
    envelope_db = [max(0., max(db - max(0, index - 1 - i) * .15 - max(0, i - index) * .45
                               for i, db in enumerate(required)))
                   for index in range(count + 22)]
    for frame in range(min(len(result) // channels, (len(envelope_db) - 1) * block)):
        index, position = divmod(frame, block)
        left, right = envelope_db[index:index + 2]
        blend = (1 - math.cos(math.pi * position / block)) / 2
        gain = 10 ** (-(left + (right - left) * blend) / 20)
        for channel in range(channels):
            result[frame * channels + channel] *= gain
    return result, max(required)


def phalanx(out):
    original_body = Fidelity / 'media/wpn_pste_mdl-556269001-source-pitched.wav'
    channels, rate, values = read_float(original_body)
    shaped = []
    for c in range(channels):
        voice = values[c::channels]
        smooth = zero_phase(voice, rate, 1350)
        shaped.append([.50 * x + .50 * y for x, y in zip(voice, smooth)])
    stem = out / 'phalanx-body.wav'
    write_float(stem, channels, rate, [v for frame in zip(*shaped) for v in frame])
    source = Fidelity / 'recipes/warp_pste-reviewed.txtp'
    recipe = []
    replacements = 0
    for line in source.read_text().splitlines():
        match = re.match(r'(\s*)(../media/\S+)(.*)', line)
        if match:
            margin, path, instructions = match.groups()
            if '##556269001.wem' in instructions:
                assert '#p 0.05  #v -11.0dB' in instructions
                instructions = instructions.replace('#p 0.05  #v -11.0dB', '#v -10.0dB')
                asset = stem
                replacements += 1
            else:
                asset = (source.parent / path).resolve()
            line = margin + os.path.relpath(asset, out).replace('\\', '/') + instructions
        recipe.append(line)
    assert replacements == 1
    descriptor = out / 'phalanx-aligned.txtp'
    descriptor.write_text('\n'.join(recipe) + '\n')
    render = out / 'phalanx-aligned.wav'
    run([DECODER, '-i', '-W', '4', '-o', render, descriptor], out / 'phalanx-render.log')
    return read_float(render)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('output', type=Path)
    output = parser.parse_args().output.resolve()
    assert output.is_relative_to(ROOT / 'work')
    output.mkdir()
    for folder in ('pcm', 'authoring', 'compiled-v1'):
        (output / folder).mkdir()
    jobs = []
    for baseline in json.loads((PREVIOUS / 'rendered.json').read_text()):
        name = baseline['bank']
        if name not in ('warp_pstb', 'warp_pste'):
            continue
        rate, channels, before = read_pcm(ROOT / baseline['wav'])
        previous = [v / 32768 for v in before]
        local_trim = 0.
        if name == 'warp_pstb':
            changed, local_trim = carnifex(channels, rate, previous)
            level = 1.
        else:
            ch, sr, changed = phalanx(output)
            assert (ch, sr) == (channels, rate)
            level = 10 ** (baseline['gainDb'] / 20)
        gain = min(level, 10 ** (-1 / 20) / max(map(abs, changed)))
        pcm = array.array('h', (round(v * gain * 32768) for v in changed))
        frames = len(pcm) // channels
        wav = output / 'pcm' / (name + '.wav')
        with wave.open(str(wav), 'wb') as file:
            file.setparams((channels, 2, rate, 0, 'NONE', 'not compressed'))
            file.writeframes(pcm.tobytes())
        event = {'bank': name, 'event': baseline['eventName'], 'audio': str(wav)}
        for ext in ('sac', 'icb', 'isb'):
            template = (TEMPLATE / ('war_avenger.' + ext)).read_bytes()
            authored = transform(template, event, ext, pcm.tobytes(), frames * 1000 // rate)
            (output / 'authoring' / (name + '.' + ext)).write_bytes(patch_sample_format(authored, rate, channels))
        after = [x / 32768 for x in pcm]
        stats = {
            'attackBefore': measure(rate, channels, before),
            'attackAfter': measure(rate, channels, pcm),
            'bassBeforeDb': [bass_rms(previous, rate, channels, a, b) for a, b in ((0, 35), (35, 90))],
            'bassAfterDb': [bass_rms(after, rate, channels, a, b) for a, b in ((0, 35), (35, 90))],
            'headroomTrimDb': round(-20 * math.log10(gain / level), 2),
            'localPeakTrimDb': round(local_trim, 2),
        }
        row = {**baseline, 'wav': str(wav.relative_to(ROOT)), 'frames': frames,
               'gainDb': baseline['gainDb'] + 20 * math.log10(gain / level), 'pistolFollowup': stats}
        jobs.append(row)
        print(name, json.dumps(stats))
    assert len(jobs) == 2
    (output / 'rendered.json').write_text(json.dumps(jobs, indent=2))


if __name__ == '__main__':
    main()
