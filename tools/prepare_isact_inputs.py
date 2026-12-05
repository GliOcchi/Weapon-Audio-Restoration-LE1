"""Prepare measured PCM inputs for ISACT; creates no banks or game changes."""
from pathlib import Path
import hashlib
import json
import math
import struct
import wave

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / 'work/reports/source-event-reconstruction.json'
OUT = ROOT / 'work/audio/isact-authoring'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def read_float(path):
    raw = path.read_bytes()
    assert raw[:4] == b'RIFF' and raw[8:12] == b'WAVE'
    pos, fmt, payload = 12, None, None
    while pos + 8 <= len(raw):
        kind, size = struct.unpack_from('<4sI', raw, pos)
        body = raw[pos + 8:pos + 8 + size]
        assert len(body) == size
        if kind == b'fmt ':
            fmt = struct.unpack_from('<HHIIHH', body)
        elif kind == b'data':
            payload = body
        pos += 8 + size + size % 2
    assert fmt is not None and payload is not None
    assert fmt[0] == 3 and fmt[5] == 32 and fmt[4] == fmt[1] * 4
    return fmt[1], fmt[2], [v[0] for v in struct.iter_unpack('<f', payload)]


def main():
    source_report = json.loads(REPORT.read_text())
    OUT.mkdir(parents=True, exist_ok=True)
    results = []
    for weapon in source_report['weapons']:
        slug = weapon['weapon'].lower()
        for preview in weapon['previews']:
            render = preview['render']
            source = ROOT / render['file']
            assert sha(source) == render['sha256']
            channels, rate, values = read_float(source)
            assert all(math.isfinite(v) and abs(v) < 1 for v in values)
            quantized = [max(-32768, min(32767, round(v * 32768))) for v in values]
            error = max(abs(v - q / 32768) for v, q in zip(values, quantized))
            assert error <= 1 / 65536
            state = preview['state'].split('=')[1]
            target = OUT / f'war_{slug}_state_{state}.wav'
            with wave.open(str(target), 'wb') as output:
                output.setnchannels(channels)
                output.setsampwidth(2)
                output.setframerate(rate)
                output.writeframes(struct.pack(f'<{len(quantized)}h', *quantized))
            with wave.open(str(target), 'rb') as check:
                assert (check.getnchannels(), check.getframerate(), check.getnframes()) == (
                    channels, rate, render['frames'])
                assert check.getsampwidth() == 2 and check.getcomptype() == 'NONE'
            results.append({'weapon': slug, 'switchValue': state,
                            'isBankDefault': state == '2213992659',
                            'bankName': f'war_{slug}',
                            'plannedDefaultEvent': f'c_war_{slug}_fire',
                            'wav': str(target.relative_to(ROOT)), 'sha256': sha(target),
                            'sourceFloatSha256': sha(source), 'channels': channels,
                            'sampleRate': rate, 'frames': render['frames'],
                            'durationSeconds': render['durationSeconds'],
                            'maxQuantizationError': error, 'gainDb': 0, 'resampled': False})
    assert len(results) == 6 and sum(row['isBankDefault'] for row in results) == 2
    manifest = {'status': 'PCM inputs validated; no ISACT banks authored or installed',
                'sourceReportSha256': sha(REPORT), 'inputs': results,
                'limits': source_report['limits'] + [
                    '16-bit quantization only; no gain, normalization or resampling.',
                    'The two bank-default cases are initial proof candidates, not every source variation.',
                    'IPS import, independent ICB/ISB identities and LE1 playback are untested.']}
    (OUT / 'INPUTS.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    (ROOT / 'work/reports/isact-input-validation.json').write_text(
        json.dumps(manifest, indent=2), encoding='utf-8')
    print('ISACT_PCM_INPUTS_OK: 6 PCM16 WAVs; 2 bank-default candidates; no gain/resampling')


if __name__ == '__main__':
    main()
