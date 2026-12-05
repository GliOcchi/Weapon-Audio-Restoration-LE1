"""Apply traced static Wwise voice pitch to complete decoded source samples.

Offline windowed-sinc resampling; no guessed EQ, reverb, random offsets or RTPC.
"""
from functools import lru_cache
import math
import re
import struct
import xml.etree.ElementTree as ET


def source_pitches(xml_path, original_recipe):
    root = ET.fromstring('<banks>' + xml_path.read_text() + '</banks>')
    objects = {int(f.get('value')): obj for obj in root.iter('object')
               if (f := obj.find("field[@name='ulID']")) is not None}
    selected = set(map(int, re.findall(r'CAkSound\[\d+\] (\d+)', original_recipe)))
    result = {}
    for oid in selected:
        obj = objects[oid]
        media = obj.find(".//field[@name='sourceID']")
        if media is None:
            continue
        cents, chain, ranges, visited = 0.0, [], [], set()
        node = obj
        while node is not None:
            nid = int(node.find("field[@name='ulID']").get('value'))
            assert nid not in visited, 'Wwise parent cycle'
            visited.add(nid)
            initial = node.find(".//object[@name='NodeInitialParams']")
            value = 0.0
            if initial is not None:
                for prop in initial.iter('object'):
                    field = prop.find("field[@name='pID']")
                    if field is None or '[Pitch]' not in field.get('valuefmt', ''):
                        continue
                    static = prop.find("field[@name='pValue']")
                    if static is not None:
                        value += float(static.get('value'))
                    else:
                        ranges.append({'node': nid, 'range': {f.get('name'): f.get('value') for f in prop.findall('field') if f.get('name') in ('min', 'max')}})
            cents += value
            chain.append({'node': nid, 'staticPitchCents': value})
            parent = node.find(".//field[@name='DirectParentID']")
            node = objects.get(int(parent.get('value'))) if parent is not None else None
        row = {'soundNode': oid, 'cents': cents, 'ratio': 2 ** (cents / 1200), 'chain': chain,
               'unappliedRandomPitchRanges': ranges, 'policy': 'Authored static pitch only; random offsets set to zero, live RTPC not simulated.'}
        key = int(media.get('value'))
        if key in result:
            assert result[key]['cents'] == cents, 'Ambiguous selected media pitch; resolve its source node explicitly'
        result[key] = row
    return result


@lru_cache(maxsize=8)
def kernel_table(ratio, half=48, phases=2048):
    cutoff = min(1.0, 1 / ratio) * 0.96
    table = []
    for phase in range(phases):
        fraction = phase / phases
        weights = []
        for offset in range(-half + 1, half + 1):
            distance = fraction - offset
            angle = math.pi * cutoff * distance
            sinc = math.sin(angle) / angle if angle else 1.0
            window = (0.42 + 0.5 * math.cos(math.pi * distance / half)
                      + 0.08 * math.cos(2 * math.pi * distance / half)) if abs(distance) <= half else 0.0
            weights.append(cutoff * sinc * window)
        total = sum(weights)
        table.append(tuple(w / total for w in weights))
    return table


def resample_voice(values, channels, cents):
    assert channels in (1, 2) and len(values) % channels == 0
    if cents == 0:
        return values.copy()
    ratio = 2 ** (cents / 1200)
    assert 0.125 <= ratio <= 8 and all(math.isfinite(v) for v in values)
    table = kernel_table(ratio)
    frames = len(values) // channels
    count = math.ceil(frames / ratio)
    result = [0.0] * (count * channels)
    half, phases = 48, len(table)
    for frame in range(count):
        position = frame * ratio
        integer = math.floor(position)
        phase = round((position - integer) * phases)
        if phase == phases:
            integer, phase = integer + 1, 0
        first = integer - half + 1
        weights = table[phase]
        start, end = max(0, -first), min(2 * half, frames - first)
        for channel in range(channels):
            result[frame * channels + channel] = sum(
                values[(first + k) * channels + channel] * weights[k] for k in range(start, end))
    return result


def write_float(path, channels, rate, values):
    assert values and all(math.isfinite(v) for v in values)
    data = struct.pack('<' + str(len(values)) + 'f', *values)
    fmt = struct.pack('<HHIIHH', 3, channels, rate, rate * channels * 4, channels * 4, 32)
    body = b'WAVEfmt ' + struct.pack('<I', len(fmt)) + fmt + b'data' + struct.pack('<I', len(data)) + data
    path.write_bytes(b'RIFF' + struct.pack('<I', len(body)) + body)


def verify_resampler():
    rate, frames = 48000, 12000
    source = [0.5 * math.sin(2 * math.pi * 440 * i / rate) for i in range(frames)]
    reports = []
    for cents in (-2147, -227, 73, 1592, 1945):
        out = resample_voice(source, 1, cents)
        ratio = 2 ** (cents / 1200)
        start, end = 160, len(out) - 160
        error = sum((out[i] - 0.5 * math.sin(2 * math.pi * 440 * ratio * i / rate)) ** 2 for i in range(start, end))
        signal = sum(out[i] ** 2 for i in range(start, end))
        snr = 10 * math.log10(signal / error)
        assert len(out) == math.ceil(frames / ratio) and snr > 60, (cents, snr)
        reports.append({'cents': cents, 'ratio': ratio, 'frames': len(out), 'toneSnrDb': snr})
    # A high-frequency input must not fold loudly into the audible band when
    # the source voice is sped up. Verify well beyond the transition band.
    high = [0.5 * math.sin(2 * math.pi * 18000 * i / rate) for i in range(frames)]
    alias = resample_voice(high, 1, 1945)[160:-160]
    attenuation = 20 * math.log10(math.sqrt(sum(v*v for v in alias) / len(alias)) / (0.5 / math.sqrt(2)))
    assert attenuation < -60, attenuation
    stereo = [v for value in source for v in (value, -value)]
    shifted = resample_voice(stereo, 2, -227)
    assert all(abs(a + b) < 1e-12 for a, b in zip(shifted[::2], shifted[1::2]))
    return {'tones': reports, 'aliasAttenuationDb': attenuation, 'stereoIndependent': True,
            'identityExact': resample_voice(source, 1, 0) == source,
            'limits': 'Mathematical resampling checks; not a claim of identical Wwise interpolation/DSP.'}
