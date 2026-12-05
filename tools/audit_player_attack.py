"""Measure the firing transient of every packaged model against the earlier mix."""
import argparse
import array
import json
import math
from pathlib import Path
import wave

from prepare_audio_fidelity_revision import ROOT, PREVIOUS


def read_pcm(path):
    with wave.open(str(path), 'rb') as pcm:
        assert pcm.getsampwidth() == 2
        return pcm.getframerate(), pcm.getnchannels(), array.array('h', pcm.readframes(pcm.getnframes()))


def lowpass(values, rate, cutoff):
    k = math.tan(math.pi * cutoff / rate)
    norm = 1 / (1 + math.sqrt(2) * k + k * k)
    b = k * k * norm
    a1, a2 = 2 * (k * k - 1) * norm, (1 - math.sqrt(2) * k + k * k) * norm
    x1 = x2 = y1 = y2 = 0.
    result = []
    for x in values:
        y = b * (x + 2 * x1 + x2) - a1 * y1 - a2 * y2
        result.append(y)
        x2, x1, y2, y1 = x1, x, y1, y
    return result


def onset_frame(samples, rate, channels):
    step = max(1, rate // 500)
    blocks = [sum(x * x for x in samples[i:i + step * channels])
              for i in range(0, min(len(samples), rate * channels // 4), step * channels)]
    assert max(blocks) > 0
    return next(i * step for i, energy in enumerate(blocks) if energy >= max(blocks) * .01)


def measure(rate, channels, samples):
    onset = onset_frame(samples, rate, channels)
    start, end = onset, onset + round(rate * .09)
    windows = ((0, 35), (35, 90))
    measurements = {}
    for channel in range(channels):
        voice = [x / 32768. for x in samples[channel:end * channels:channels]]
        low = lowpass(voice, rate, 900)
        smooth = lowpass(voice, rate, 2400)
        high = [x - y for x, y in zip(voice, smooth)]
        for label, band in [('body', low), ('edge', high), ('full', voice)]:
            for first, last in windows:
                section = band[start + round(rate * first / 1000):start + round(rate * last / 1000)]
                key = f'{label}{first}-{last}'
                measurements.setdefault(key, []).append(sum(x * x for x in section) / len(section))
    return {'onsetMs': round(1000 * onset / rate, 2), **{
        k: round(10 * math.log10(max(1e-12, sum(v) / channels)), 2) for k, v in measurements.items()}}


def audit(previous, current):
    prior = {job['bank']: job for job in json.loads(previous.read_text())}
    rows = []
    for job in json.loads(current.read_text()):
        old = measure(*read_pcm(ROOT / prior[job['bank']]['wav']))
        new = measure(*read_pcm(ROOT / job['wav']))
        delta = {k: round(new[k] - old[k], 2) for k in old if k != 'onsetMs'}
        rows.append({'bank': job['bank'], 'event': job['event'],
                     'old': old, 'current': new, 'deltaDb': delta,
                     'removedLateActions': job['removedLateActions']})
    return rows


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('report', type=Path)
    args = parser.parse_args()
    rows = audit(PREVIOUS, ROOT / 'work/audio-fidelity-20261118/rendered.json')
    args.report.write_text(json.dumps(rows, indent=2))
    for row in sorted(rows, key=lambda r: r['deltaDb']['body0-35']):
        d = row['deltaDb']
        print(row['bank'], row['event'].split('.')[-1],
              d['body0-35'], d['body35-90'], d['edge0-35'])
