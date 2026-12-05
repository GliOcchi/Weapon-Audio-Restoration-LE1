"""Validate isolated authored/compiled banks against the six prepared PCM jobs."""
from pathlib import Path
import array
import hashlib
import json
import math
import struct
import subprocess
import wave

ROOT = Path(__file__).resolve().parents[1]
KIT = ROOT / 'work/Conversao_Manual_ISACT'


def chunks(raw):
    offset = 0
    while offset < len(raw):
        tag = raw[offset:offset+4]
        length = struct.unpack_from('<I', raw, offset+4)[0]
        data = raw[offset+8:offset+8+length]
        assert len(data) == length
        yield tag, data
        if tag in (b'RIFF', b'LIST'):
            yield from chunks(data[4:])
        offset += 8 + length + length % 2
    assert offset == len(raw)


def main():
    jobs = json.loads((KIT / 'MANIFESTO.json').read_text())['jobs']
    output = ROOT / 'work/audio/isact-decoded-validation'
    output.mkdir(exist_ok=True)
    rows = []
    for job in jobs:
        folder = KIT / job['folder']
        record = json.loads((folder / 'ULTIMA_COMPILACAO.json').read_text())
        assert record['basicChecksPassed'] and record['sourceHashesUnchanged']
        project = folder / '02_Projeto'
        with wave.open(str(KIT / job['audio'])) as wav:
            original = wav.readframes(wav.getnframes())
        sample = dict(chunks((project / (job['bank'] + '.isb')).read_bytes()))
        assert sample[b'data'] == original
        event = dict(chunks((project / (job['bank'] + '.icb')).read_bytes()))
        assert event[b'titl'].decode('utf-16le').rstrip('\0') == job['event']
        assert event[b'trks'] == struct.pack('<I', 1)
        assert event[b'loop'] == b'\0' * 4
        assert event[b'gbst'] == struct.pack('<f', 1)
        assert struct.unpack_from('<I', event[b'info'], 4)[0] == 100
        assert struct.unpack_from('<I', event[b'sndt'], 12)[0] == 100
        assert event[b'silt'] == b''
        compiled = KIT / record['output'] / (job['bank'] + '.isb')
        decoded = output / (job['bank'] + '.wav')
        decoder = ROOT / 'work/tools/vgmstream-r2168/vgmstream-cli.exe'
        result = subprocess.run([str(decoder), '-o', str(decoded), str(compiled)], capture_output=True, text=True, check=True)
        (output / (job['bank'] + '.txt')).write_text(result.stdout + result.stderr)
        with wave.open(str(decoded)) as wav:
            assert (wav.getnchannels(), wav.getframerate(), wav.getnframes(), wav.getsampwidth()) == (2, 48000, job['frames'], 2), (job['bank'], wav.getparams())
            actual = wav.readframes(wav.getnframes())
        a, b = array.array('h', original), array.array('h', actual)
        signal = sum(x*x for x in a)
        error = sum((x-y)**2 for x,y in zip(a,b))
        snr = 10 * math.log10(signal / error) if error else None
        assert snr is None or snr > 20, (job['bank'], snr)
        rows.append({'bank': job['bank'], 'frames': job['frames'], 'rate': 48000, 'channels': 2,
                     'sourcePcmExact': True, 'oneTrackChance100NoLoop': True,
                     'decodedSnrDb': snr, 'compiledSha256': hashlib.sha256(compiled.read_bytes()).hexdigest()})
    report = {'status': 'Six isolated bank pairs compiled and decoded; not installed', 'banks': rows,
              'limitations': 'Local prototype IDs retained: independent runtime identity allocation, spatialization, subjective audition and LE1 playback remain pending.'}
    (ROOT / 'work/reports/authored-isact-validation.json').write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
