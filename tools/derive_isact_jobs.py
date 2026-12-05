"""Derive local authoring candidates from the GUI-authored one-track prototype.

Preserves local IDs: these isolated projects require identity allocation before
co-loading in LE1. Does not edit game files or existing authoring files.
"""
from pathlib import Path
import hashlib
import json
import struct
import wave

ROOT = Path(__file__).resolve().parents[1]
KIT = ROOT / 'work/Conversao_Manual_ISACT'
TEMPLATE = KIT / '01_Converter/01_Avenger/02_Projeto'


def chunk(tag, data):
    return tag + struct.pack('<I', len(data)) + data + b'\0' * (len(data) % 2)


def transform(raw, job, extension, pcm, duration, parent=b''):
    result = b''
    offset = 0
    while offset < len(raw):
        tag = raw[offset:offset + 4]
        size = struct.unpack_from('<I', raw, offset + 4)[0]
        data = raw[offset + 8:offset + 8 + size]
        assert len(data) == size
        if tag in (b'RIFF', b'LIST'):
            data = data[:4] + transform(data[4:], job, extension, pcm, duration, data[:4])
        elif tag == b'titl':
            name = job['event'] if parent == b'snde' else job['bank'] + ('.wav' if parent == b'samp' else '.' + extension)
            data = (name + '\0').encode('utf-16le')
        elif tag == b'ctdx' and data:
            assert len(data) == 268 and data[260:264] == b'snde'
            name = (job['event'] + '\0').encode('utf-16le')
            assert len(name) <= 256
            data = data[:4] + name.ljust(256, b'\0') + data[260:]
        elif tag == b'icbr':
            data = ('.\\' + job['bank'] + '.icb\0').encode('utf-16le')
        elif tag == b'isbr':
            data = data[:4] + ('.\\' + job['bank'] + '.isb\0').encode('utf-16le')
        elif tag == b'path':
            data = (str(KIT / job['audio']) + '\0').encode('utf-16le')
        elif tag == b'data':
            data = pcm
        elif tag == b'sinf':
            assert len(data) == 20
            data = data[:4] + struct.pack('<I', duration) + data[8:12] + struct.pack('<I', len(pcm)) + data[16:]
        result += chunk(tag, data)
        offset += 8 + size + size % 2
    assert offset == len(raw)
    return result


def main():
    manifest = json.loads((KIT / 'MANIFESTO.json').read_text(encoding='utf-8'))
    templates = {ext: (TEMPLATE / ('war_avenger.' + ext)).read_bytes() for ext in ('sac', 'icb', 'isb')}
    records = []
    for job in manifest['jobs'][1:]:
        folder = KIT / job['folder'] / '02_Projeto'
        targets = [folder / (job['bank'] + '.' + ext) for ext in templates]
        if any(p.exists() for p in targets):
            raise FileExistsError('Preserving existing authoring files: ' + str(folder))
        wav = KIT / job['audio']
        assert hashlib.sha256(wav.read_bytes()).hexdigest().upper() == job['wavSha256']
        with wave.open(str(wav), 'rb') as audio:
            assert (audio.getnchannels(), audio.getsampwidth(), audio.getframerate()) == (2, 2, 48000)
            pcm = audio.readframes(audio.getnframes())
            duration = int(audio.getnframes() * 1000 / audio.getframerate())
        for ext, raw in templates.items():
            result = transform(raw, job, ext, pcm, duration)
            target = folder / (job['bank'] + '.' + ext)
            target.write_bytes(result)
            records.append({'path': str(target.relative_to(ROOT)), 'bytes': len(result), 'sha256': hashlib.sha256(result).hexdigest()})
    report = {'status': 'Derived isolated candidates; editor/compiler validation pending',
              'limitations': 'Prototype local IDs retained; allocate independent IDs before LE1 integration. No playback equivalence or game verification.',
              'files': records}
    (ROOT / 'work/reports/derived-isact-jobs.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print('Derived five candidates; source prototype unchanged.')


if __name__ == '__main__':
    main()
