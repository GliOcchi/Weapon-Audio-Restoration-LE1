"""Summarize locally extracted proof-of-concept banks without converting or mixing audio."""
import json
import pathlib
import struct

ROOT = pathlib.Path(__file__).resolve().parents[1]
results = []
for weapon in ('Avenger', 'Mattock'):
    folder = ROOT / 'work/audio' / weapon
    bank = json.loads((folder / 'banks.json').read_text())[0]
    exports = json.loads((ROOT / 'work/reports' / ('le3-' + weapon.lower() + '.json')).read_text())
    events = []
    for export in exports:
        if export['cls'] != 'WwiseEvent' or '_p_' not in export['path'].lower() or 'fire' not in export['path'].lower():
            continue
        event_id = next(int(p['value']) & 0xffffffff for p in export['properties'] if p['name'] == 'Id')
        event = next(x for x in bank['hirc'] if x['Type'] == 'Event' and int(x['ID']) == event_id)
        actions = [next(x for x in bank['hirc'] if int(x['ID']) == action) for action in event['EventActions']]
        events.append({'path': export['path'], 'id': event_id, 'actions': actions})
    media = []
    for entry in bank['media']:
        data = (folder / (str(entry['id']) + '.wem')).read_bytes()
        assert data[:4] == b'RIFF' and data[8:12] == b'WAVE'
        offset = 12
        fmt = None
        while offset + 8 <= len(data):
            chunk, size = struct.unpack_from('<4sI', data, offset)
            if chunk == b'fmt ':
                tag, channels, rate = struct.unpack_from('<HHI', data, offset + 8)
                fmt = {'codecTag': hex(tag), 'channels': channels, 'sampleRate': rate}
            offset += 8 + size + size % 2
        assert fmt is not None
        media.append({**entry, **fmt})
    results.append({'weapon': weapon, 'bank': bank['path'], 'bankId': bank['bankId'], 'bankVersion': bank['version'],
                    'bankSha256': bank['sha256'], 'playerFiringEvents': events, 'allEmbeddedMedia': media,
                    'conversionStatus': 'not converted; full event reconstruction and LE1 routing remain pending'})
(ROOT / 'work/reports/poc-source-audio.json').write_text(json.dumps(results, indent=2))
for result in results:
    print(result['weapon'], 'event IDs', [x['id'] for x in result['playerFiringEvents']],
          'action counts', [len(x['actions']) for x in result['playerFiringEvents']],
          'embedded media', len(result['allEmbeddedMedia']),
          'formats', sorted({(x['codecTag'], x['channels'], x['sampleRate']) for x in result['allEmbeddedMedia']}))
