"""Reconstruct mapped player fire events, then prepare a flat ISACT batch."""
from pathlib import Path
import argparse
import json
import math
import re
import struct
import subprocess
import sys
import wave
import xml.etree.ElementTree as ET

from prepare_source_events import measure_float_wave
from prepare_isact_inputs import read_float
from derive_isact_jobs import transform, TEMPLATE

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'work/player-full'
WWISER = ROOT / 'work/tools/wwiser-v20260808/wwiser.pyz'
DECODER = ROOT / 'work/tools/vgmstream-r2168/vgmstream-cli.exe'
INIT = ROOT / 'work/audio/Init/SFXWwise_Init.Init.bnk'


def run(args, log):
    result = subprocess.run(list(map(str, args)), cwd=ROOT, capture_output=True, text=True)
    log.write_text(result.stdout + result.stderr, encoding='utf-8')
    if result.returncode:
        raise RuntimeError('Tool failed; see ' + str(log))
    return result.stdout + result.stderr


def main():
    global BASE, WWISER
    parser = argparse.ArgumentParser()
    parser.add_argument('--base', type=Path, default=BASE)
    parser.add_argument('--wwiser', type=Path, default=WWISER)
    options = parser.parse_args()
    BASE = options.base.resolve()
    WWISER = options.wwiser.resolve()
    assert BASE.is_relative_to(ROOT / 'work')
    roster = json.loads((BASE / 'roster.json').read_text())
    author = BASE / 'authoring'
    author.mkdir(exist_ok=True)
    pcm_dir = BASE / 'pcm'
    pcm_dir.mkdir(exist_ok=True)
    templates = {e: (TEMPLATE / ('war_avenger.' + e)).read_bytes() for e in ('sac', 'icb', 'isb')}
    rows = []
    for job in roster['jobs']:
        folder = ROOT / job['sourceFolder']
        report_path = folder / 'render-report.json'
        if report_path.exists():
            rows.append(json.loads(report_path.read_text()))
            continue
        bank = folder / job['bankPath']
        txtps = folder / 'txtp'
        txtps.mkdir(exist_ok=True)
        dump = folder / 'parsed'
        args = [sys.executable, WWISER, '-d', 'xml', '-dn', dump.relative_to(ROOT), '-g', '-gwd', '-gv', '0dB',
                '-go', txtps.relative_to(ROOT), '-gf', str(job['eventId']), '--', INIT.relative_to(ROOT), bank.relative_to(ROOT)]
        log = run(args, folder / 'wwiser.log')
        defaults = {}
        xml = ET.fromstring('<banks>' + dump.with_suffix('.xml').read_text(encoding='utf-8') + '</banks>')
        for obj in xml.iter('object'):
            fields = {f.get('name'): f.get('value') for f in obj.findall('field')}
            if 'ulDefaultSwitch' in fields:
                defaults[fields['ulGroupID']] = fields['ulDefaultSwitch']
        candidates = []
        for p in txtps.glob('*.txtp'):
            text = p.read_text()
            if not re.search(r'CAkEvent\[\d+\] ' + str(job['eventId']) + r'\b', text):
                continue
            states = dict(re.findall(r'(\d+)=(\d+)', p.name))
            score = sum(defaults.get(g) == s for g, s in states.items())
            mismatch = sum(g in defaults and defaults[g] != s for g, s in states.items())
            candidates.append((mismatch, -score, p.name, p))
        if not candidates:
            raise RuntimeError(job['id'] + ': no source event recipe; inspect ' + str(folder))
        candidates.sort()
        selected = candidates[0][3]
        if candidates[0][0]:
            raise RuntimeError(job['id'] + ': declared switch default unavailable')
        text = selected.read_text()
        assert 'master volume: auto' not in text
        external = sorted(set(re.findall(r'^\s*wem/(\d+)\.wem', text, re.M)))
        missing = [i for i in external if not (txtps / 'wem' / (i + '.wem')).exists()]
        if missing:
            run(['dotnet', ROOT / 'tools/Inspector/bin/Debug/net8.0/Inspector.dll', 'streammedia',
                 job['sourcePackage'], txtps / 'wem', ','.join(missing)], folder / 'external-media.log')
        rendered = folder / 'fire-default-float.wav'
        decode_log = run([DECODER, '-i', '-W', '4', '-o', rendered, selected], folder / 'render.log')
        if 'missing ' in decode_log.lower():
            raise RuntimeError(job['id'] + ': missing source media')
        measurement = measure_float_wave(rendered)
        channels, rate, values = read_float(rendered)
        assert channels in (1, 2) and values and all(math.isfinite(v) for v in values)
        assert 0 < measurement['durationSeconds'] < 30, (job['id'], measurement)
        # Attenuate only if needed to avoid PCM clipping; never auto boost.
        gain = min(1.0, (10 ** (-1 / 20)) / measurement['peak'])
        quantized = [max(-32768, min(32767, round(v * gain * 32768))) for v in values]
        assert max(abs(v * gain - q / 32768) for v, q in zip(values, quantized)) <= 1 / 65536
        wav = pcm_dir / (job['bank'] + '.wav')
        with wave.open(str(wav), 'wb') as w:
            w.setparams((channels, 2, rate, 0, 'NONE', 'not compressed'))
            pcm = struct.pack('<' + str(len(quantized)) + 'h', *quantized)
            w.writeframes(pcm)
        derived_job = {'bank': job['bank'], 'event': 'c_' + job['bank'] + '_fire', 'audio': str(wav)}
        for ext, raw in templates.items():
            target = author / (job['bank'] + '.' + ext)
            if target.exists():
                raise FileExistsError('Preserving existing authoring: ' + str(target))
            result = transform(raw, derived_job, ext, pcm, int(measurement['durationSeconds'] * 1000))
            # Prototype is stereo 48 kHz. Preserve actual rendered rate/channel count.
            result = patch_sample_format(result, rate, channels)
            target.write_bytes(result)
        row = {**job, 'recipe': str(selected.relative_to(ROOT)), 'recipeChoices': len(candidates),
               'switchDefaults': defaults, 'measurement': measurement, 'gainDb': 20 * math.log10(gain),
               'wav': str(wav.relative_to(ROOT)), 'eventName': derived_job['event'],
               'rate': rate, 'channels': channels, 'frames': len(values) // channels,
               'limits': 'Declared switch default and deterministic random choice; not live source RTPC/environment capture.'}
        report_path.write_text(json.dumps(row, indent=2))
        rows.append(row)
        (BASE / 'render-progress.json').write_text(json.dumps(rows, indent=2))
        print('RENDERED', job['id'], round(measurement['durationSeconds'], 3), 'seconds', flush=True)
    (BASE / 'rendered.json').write_text(json.dumps(rows, indent=2))
    print('PLAYER_RENDER_BATCH_READY', len(rows))


def patch_sample_format(raw, rate, channels):
    from derive_isact_jobs import chunk
    result, o = b'', 0
    while o < len(raw):
        tag = raw[o:o+4]
        n = struct.unpack_from('<I', raw, o+4)[0]
        data = raw[o+8:o+8+n]
        if tag in (b'RIFF', b'LIST'):
            data = data[:4] + patch_sample_format(data[4:], rate, channels)
        elif tag == b'sinf':
            data = data[:8] + struct.pack('<I', rate) + data[12:]
        elif tag == b'chnk':
            data = struct.pack('<I', channels)
        elif tag == b'chfl':
            data = struct.pack('<I', (1 << channels) - 1)
        result += chunk(tag, data)
        o += 8 + n + n % 2
    assert o == len(raw)
    return result


if __name__ == '__main__':
    main()
