"""Generate a logging-only MergeMod from locally decompiled game functions."""
import hashlib
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
REPORTS = ROOT / 'work/reports'
OUT = ROOT / 'work/probe-source'
OUT.mkdir(parents=True, exist_ok=True)

def function(text, name):
    match = re.search(r'^public[^\n]*\bfunction\s+(?:\w+\s+)?' + name + r'\(', text, re.M)
    if match is None:
        raise ValueError(f'Missing function {name}')
    start = text.index('{', match.start())
    depth = 1
    end = start + 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[match.start():end]

def log(event, cue=False):
    return '''    if (Instigator != None && Instigator.IsHumanControlled() && m_oItem != None)
    {
        LogInternal("AWAR|event=%s|weapon=" $ string(Self) $ "|manufacturer=" $ string(m_oItem.m_manufacturer) $ "|item=" $ string(m_oItem)%s);
        if (SkelMeshComp != None)
        {
            LogInternal("AWAR|model=" $ string(SkelMeshComp.SkeletalMesh));
        }
    }
''' % (event, ' $ "|cue=" $ string(SoundCue)' if cue else '')

targets = [('BioWeapon', 'ProxyPlaySound'), ('BioWeaponRanged', 'FireOn')]
checks, changes, originals = [], [], {}
for cls, name in targets:
    original = function((REPORTS / 'scripts' / (cls + '.uc')).read_text(), name)
    originals[cls + '.' + name] = hashlib.sha256(original.encode()).hexdigest()
    if name == 'ProxyPlaySound':
        if re.sub(r'\s+', ' ', original).strip() != 'public event function ProxyPlaySound(SoundCue SoundCue) { PlaySound(SoundCue); }':
            raise ValueError('Unrecognized ProxyPlaySound baseline')
        updated = original.replace('    PlaySound(SoundCue);', log('ProxyPlaySound', True) + '    PlaySound(SoundCue);')
    else:
        anchor = '    local BioVisualEffect Effect;'
        if original.count(anchor) != 1:
            raise ValueError('Unrecognized FireOn baseline')
        updated = original.replace(anchor, anchor + '\n\n' + log('FireOn'))
    # The recipe only inserts logging blocks. No original statement may change.
    inserted = log(name, name == 'ProxyPlaySound')
    if name == 'FireOn':
        inserted = '\n\n' + inserted
    if updated.replace(inserted, '') != original:
        raise ValueError('Original function changed')
    filename = cls + '.' + name + '.uc'
    (OUT / filename).write_text(updated + '\n')
    checks.append({'target': cls + '.' + name, 'source': str(OUT / filename)})
    changes.append({'entryname': cls + '.' + name, 'scriptupdate': {'scriptfilename': filename}})
(OUT / 'checks.json').write_text(json.dumps(checks, indent=2))
(OUT / 'baseline-functions.json').write_text(json.dumps(originals, indent=2))
(OUT / 'AudioRoutingProbe.json').write_text(json.dumps({'game': 'LE1', 'files': [{'filename': 'SFXGame.pcc', 'changes': changes}]}, indent=2))
print('Prepared', len(changes), 'logging-only function updates')
