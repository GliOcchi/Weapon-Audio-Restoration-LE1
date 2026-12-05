"""Author a short onset body layer for measured regressions and reported sounds."""
import argparse
import array
import json
import math
from pathlib import Path
import wave

from audit_player_attack import ROOT, lowpass, measure, onset_frame, read_pcm
from prepare_audio_fidelity_revision import TEMPLATE, transform, patch_sample_format
from prepare_isact_inputs import read_float

BASE = ROOT / 'work/audio-fidelity-20261118'
REPORTED = {'warp_pstb': 2.3, 'warp_pste': 3.5, 'warp_psta': 2.3}


def body(values, rate):
    def zero_phase(cutoff):
        return lowpass(lowpass(values, rate, cutoff)[::-1], rate, cutoff)[::-1]

    return [low - sub for low, sub in zip(zero_phase(900), zero_phase(75))]


def envelope(frame, rate, hold, end):
    ms = frame * 1000 / rate
    if ms < 0 or ms >= end:
        return 0.
    if ms < 1:
        return (1 - math.cos(math.pi * ms)) / 2
    if ms <= hold:
        return 1.
    return (1 + math.cos(math.pi * (ms - hold) / (end - hold))) / 2


def mix(job, target, output):
    bank = job['bank']
    rate, channels, original = read_pcm(ROOT / job['wav'])
    assert rate == 48000
    onset = onset_frame(original, rate, channels)
    # Phalanx's existing 50 ms layer has a strong low transient immediately
    # within its sample. Use a filtered copy at the firing onset.
    body_source = None
    if bank == 'warp_pste':
        source = BASE / 'media/wpn_pste_mdl-556269001-source-pitched.wav'
        count, source_rate, body_source = read_float(source)
        assert source_rate == rate and count in (1, channels)
    # Predator already gained body at the start. Fill the dip after its
    # 25 ms peak, where the earlier mix measured stronger.
    start = round(rate * .030) if bank == 'warp_psta' else 0
    hold, end = (12, 39) if body_source is not None else (53, 90)
    stop = onset + round(rate * end / 1000)
    size = min(len(original) // channels, stop + rate // 25)
    overlays = []
    for channel in range(channels):
        if body_source is None:
            voice = [x / 32768 for x in original[channel:size * channels:channels]]
        else:
            voice = [0.] * onset + body_source[channel % count::count]
            voice = (voice + [0.] * size)[:size]
        overlays.append(body(voice, rate))
    segment = [x / 32768 for x in original[:stop * channels]]
    layer = [overlays[c][i] * envelope(i - onset - start, rate, hold - start * 1000 / rate, end - start * 1000 / rate)
             for i in range(stop) for c in range(channels)]
    # Keep the earlier body as a natural overlay. Match a measured increase
    # across the attack, and cap the adjustment and PCM peak independently.
    baseline = measure(rate, channels, original)
    key = 'body0-35' if bank not in ('warp_psta', 'warp_blsi') else 'body35-90'
    ceiling = 10 ** (-1 / 20)
    original_peak = max(abs(x) for x in original) / 32768

    def candidate(amount, full=False):
        mixed = [x + y * amount for x, y in zip(segment, layer)]
        gain = min(1., ceiling / max(original_peak, max(map(abs, mixed))))
        pcm = array.array('h', (round(x * gain * 32768) for x in mixed))
        end_index = len(original) if full else min(len(original), rate * channels // 4)
        pcm.extend(round(x * gain) for x in original[len(segment):end_index])
        measured = measure(rate, channels, pcm)
        return pcm, gain, measured

    # The mixed waveform can move the peak or change phase relationships.
    # Pick the closest increase while allowing at most 2 dB of headroom trim.
    trials = []
    for step in range(1, 29):
        amount = step / 20
        pcm, gain, measured = candidate(amount)
        increase = measured[key] - baseline[key]
        trim = -20 * math.log10(gain)
        if trim <= 2 and increase > 0.5:
            trials.append((abs(increase - target) + .22 * trim, amount, gain, measured))
    if not trials:
        raise ValueError(f'{bank}: no useful increase within headroom')
    _, amount, gain, measured = min(trials, key=lambda row: row[0])
    pcm, _, _ = candidate(amount, full=True)
    wav = output / 'pcm' / (bank + '.wav')
    with wave.open(str(wav), 'wb') as file:
        file.setparams((channels, 2, rate, 0, 'NONE', 'not compressed'))
        file.writeframes(pcm.tobytes())
    frames = len(pcm) // channels
    event = {'bank': bank, 'event': job['eventName'], 'audio': str(wav)}
    for ext in ('sac', 'icb', 'isb'):
        template = (TEMPLATE / ('war_avenger.' + ext)).read_bytes()
        authored = transform(template, event, ext, pcm.tobytes(), frames * 1000 // rate)
        (output / 'authoring' / (bank + '.' + ext)).write_bytes(patch_sample_format(authored, rate, channels))
    return {**job, 'wav': str(wav.relative_to(ROOT)), 'gainDb': job['gainDb'] + 20 * math.log10(gain),
            'attackRevision': {'baseline': baseline, 'new': measured, 'bodyIncreaseDb': round(measured[key] - baseline[key], 2),
                               'referenceBand': key, 'overlayGain': amount,
                               'headroomTrimDb': round(-20 * math.log10(gain), 2),
                               'overlayEndMs': end, 'onsetSourceMediaId': 556269001 if body_source is not None else None}}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('audit', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    assert output.is_relative_to(ROOT / 'work')
    output.mkdir()
    for name in ('pcm', 'authoring', 'compiled-v1'):
        (output / name).mkdir()
    measured = {r['bank']: r['deltaDb'] for r in json.loads(args.audit.read_text())}
    selected = {}
    for bank, delta in measured.items():
        early, late = delta['body0-35'], delta['body35-90']
        if early <= -2 or late <= -2.5 or (early <= -1.5 and delta['edge0-35'] - early >= 3):
            selected[bank] = min(3., max(-early, -late, 2.))
    selected.update(REPORTED)
    jobs = json.loads((BASE / 'rendered.json').read_text())
    changed = [mix(job, selected[job['bank']], output) for job in jobs if job['bank'] in selected]
    (output / 'rendered.json').write_text(json.dumps(changed, indent=2))
    for job in changed:
        data = job['attackRevision']
        print(job['bank'], data['referenceBand'], '+dB', data['bodyIncreaseDb'], 'peak trim dB', data['headroomTrimDb'])


if __name__ == '__main__':
    main()
