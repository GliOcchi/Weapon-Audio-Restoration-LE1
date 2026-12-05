"""Check every compiled player sound and create independent embedded bank pairs."""
from pathlib import Path
import argparse
import array
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import math
import struct
import subprocess
import wave

from validate_authored_isact import chunks
from prepare_source_events import measure_float_wave

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'work/player-full'


def validate(job):
    bank = job['bank']
    source = BASE / 'authoring' / (bank + '.isb')
    compiled = BASE / 'compiled-v1' / (bank + '.isb')
    with wave.open(str(ROOT / job['wav'])) as wav:
        original = wav.readframes(wav.getnframes())
    authored = dict(chunks(source.read_bytes()))
    assert authored[b'data'] == original
    assert struct.unpack_from('<I', authored[b'sinf'], 12)[0] == len(original)
    icb = dict(chunks((BASE / 'compiled-v1' / (bank + '.icb')).read_bytes()))
    assert icb[b'titl'].decode('utf-16le').rstrip('\0') == job['eventName']
    assert icb[b'loop'] == b'\0' * 4 and icb[b'trks'] == struct.pack('<I', 1)
    track = icb.get(b'sdtf', icb.get(b'sndt'))
    assert struct.unpack_from('<I', track, 12)[0] == 100
    assert icb[b'silt'] == b''
    output = BASE / 'decoded' / (bank + '.wav')
    decoder = ROOT / 'work/tools/vgmstream-r2168/vgmstream-cli.exe'
    result = subprocess.run([str(decoder), '-o', str(output), str(compiled)], capture_output=True, text=True, check=True)
    output.with_suffix('.log').write_text(result.stdout + result.stderr)
    float_output = output.with_name(output.stem + '-float.wav')
    subprocess.run([str(decoder), '-W', '4', '-o', str(float_output), str(compiled)], capture_output=True, text=True, check=True)
    compressed_measurement = measure_float_wave(float_output)
    assert compressed_measurement['samplesAboveUnity'] == 0, (bank, 'Codec overshoot', compressed_measurement['peak'])
    with wave.open(str(output)) as wav:
        assert (wav.getnchannels(), wav.getframerate(), wav.getnframes(), wav.getsampwidth()) == (job['channels'], job['rate'], job['frames'], 2), (bank, wav.getparams())
        actual = wav.readframes(wav.getnframes())
    a, b = array.array('h', original), array.array('h', actual)
    signal = sum(x*x for x in a)
    error = sum((x-y)**2 for x,y in zip(a,b))
    snr = 10 * math.log10(signal/error) if error else 999
    assert snr > 20, (bank, snr)
    target = BASE / 'pairs' / (bank + '.bin')
    if not target.exists():
        result = subprocess.run(['dotnet', str(ROOT / 'tools/Inspector/bin/Debug/net8.0/Inspector.dll'), 'isactpair',
                                 str(BASE / 'compiled-v1' / (bank + '.icb')), str(compiled), str(target)], capture_output=True, text=True, check=True)
    raw = target.read_bytes()
    split = struct.unpack_from('<I', raw)[0]
    embedded = dict(chunks(raw[split:]))
    assert embedded[b'data'] == dict(chunks(compiled.read_bytes()))[b'data']
    return {'bank': bank, 'mesh': job['mesh'], 'channels': job['channels'], 'rate': job['rate'], 'frames': job['frames'],
            'decodedSnrDb': snr, 'sourcePcmExact': True, 'embeddedOggExact': True, 'pairRoundtrip': True,
            'pairSha256': hashlib.sha256(raw).hexdigest(), 'gainDb': job['gainDb'],
            'decodedFloatPeak': compressed_measurement['peak'], 'decodedSamplesAboveUnity': compressed_measurement['samplesAboveUnity']}


def main():
    global BASE
    parser = argparse.ArgumentParser()
    parser.add_argument('--base', type=Path, default=BASE)
    parser.add_argument('--report', type=Path, default=ROOT / 'work/reports/player-full-audio-validation.json')
    options = parser.parse_args()
    BASE = options.base.resolve()
    assert BASE.is_relative_to(ROOT / 'work')
    jobs = json.loads((BASE / 'rendered.json').read_text())
    (BASE / 'decoded').mkdir(exist_ok=True)
    (BASE / 'pairs').mkdir(exist_ok=True)
    log = (BASE / 'batch-compiler.log').read_text(errors='replace')
    assert '0 Errors and 0 Warnings' in log and log.count('Quality 1.000') == len(jobs)
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(validate, jobs))
    report = {'status': 'Full player audio batch compiled, decoded and paired', 'jobs': rows,
              'compilerExecutions': 1, 'errors': 0, 'warnings': 0, 'sourceRateChannelsFramesPreserved': True,
              'runtimeVerified': False, 'npcExcluded': True}
    options.report.write_text(json.dumps(report, indent=2))
    print('PLAYER_BATCH_VALIDATED', len(rows), 'pairs; SNR', min(r['decodedSnrDb'] for r in rows), 'to', max(r['decodedSnrDb'] for r in rows))


if __name__ == '__main__':
    main()
