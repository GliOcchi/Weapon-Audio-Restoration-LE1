"""Validate the local custom-save schemas against the captured native copy rule.

Reads only the installed package, generated schema report, captured image, and
decompiled load/save methods. Writes a project-local static evidence report.
"""
import hashlib
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent / 'work/pydeps'))
from capstone import Cs, CS_ARCH_X86, CS_MODE_64

REPORTS = ROOT / 'work/reports'
schema = json.loads((REPORTS / 'persistence-schema-audit.json').read_text(encoding='utf-8-sig'))
package = pathlib.Path(schema['package'])
if hashlib.sha256(package.read_bytes()).hexdigest().upper() != schema['packageSha256']:
    raise ValueError('Installed package changed; rerun Inspector saveaudit first')

capture = ROOT / 'work/native/20261105-200010/MassEffect1.mapped.bin'
image = capture.read_bytes()
image_hash = hashlib.sha256(image).hexdigest()
if image_hash != '58ee1d4697bedf602c819822a9637cb8a84a288f07994cd7146df0c3b6925f6e':
    raise ValueError('Unsupported capture; native offsets are evidence for this image only')
base = int(json.loads(capture.with_suffix('.json').read_text(encoding='utf-8-sig'))['imageBase'], 16)
disassembler = Cs(CS_ARCH_X86, CS_MODE_64)

def native_rule(start):
    body = []
    for instruction in disassembler.disasm(image[start:start + 0x400], base + start):
        body.append(instruction)
        if instruction.mnemonic == 'ret':
            break
    def find(mnemonic, operands, count=1):
        matches = [i for i in body if i.mnemonic == mnemonic and i.op_str == operands]
        if len(matches) != count:
            raise ValueError(f'Unexpected native instruction {mnemonic} {operands}')
        return matches[0]
    mask = find('movabs', 'rax, 0x2000000000000000', count=2)
    test = find('test', 'qword ptr [rbx + 0x78], rax')
    find('mov', 'rdi, qword ptr [rsp + 0x88]')  # save-object argument
    find('mov', 'rdi, qword ptr [rdi + 0x50]')  # save-object class
    find('mov', 'rbx, qword ptr [rdi + 0x70]')  # class field chain
    call = find('call', hex(base + 0x12A8C0))  # property lookup by name
    if not mask.address < test.address < call.address:
        raise ValueError('Unexpected save-field filtering order')
    return {'entryRva': hex(start), 'flagLoadRva': hex(mask.address - base),
            'flagTestRva': hex(test.address - base), 'nameLookupRva': hex(call.address - base),
            'iterates': 'save-object class fields', 'requiresMask': schema['bioSaveMask']}

rules = {name: native_rule(rva) for name, rva in
         [('CopyToSaveObject', 0x12F5C0), ('CopyFromSaveObject', 0x12F2D0)]}
for name, entry in schema['schemas'].items():
    if entry['appearanceFieldPresent'] or entry['privateRouteFieldPresent']:
        raise ValueError(f'Private route field reached save schema: {name}')
weapon = schema['schemas']['BioItemXModdableSaveObject']
copied = sorted(x['target']['name'] for x in weapon['automaticallyCopiedFields'])
if copied != ['m_manufacturer', 'm_nID', 'm_plotConditionalID']:
    raise ValueError('Unexpected automatic weapon save fields')

inventory = (REPORTS / 'persistence-scripts/BioInventorySaveObject.uc').read_text(encoding='utf-8-sig')
pawn = (REPORTS / 'persistence-scripts/BioPawnBehaviorSaveObject.uc').read_text(encoding='utf-8-sig')
xmods = (REPORTS / 'property-route-scripts/BioItemXModdable.uc').read_text(encoding='utf-8-sig')
for text, required in [
    (inventory, ['Inv.m_aItem[I].WriteSaveObject(Outer)', "Class'BioItemImporter'.static.LoadGameItem(", 'Item.ReadSaveObject(m_aItem[I])']),
    (pawn, ['m_QuickSlotArray[I].m_oItem.WriteSaveObject(Outer)', "Class'BioItemImporter'.static.LoadGameItem(m_QuickSlotArray[I].m_nID", 'Item.ReadSaveObject(m_QuickSlotArray[I])']),
    (xmods, ["Class'BioItemImporter'.static.LoadGameItem(pXModSaveObject.m_nID", 'pXMod.ReadSaveObject(pXModSaveObject)'])]:
    for expression in required:
        if expression not in text:
            raise ValueError('Unrecognized item serialization/reconstruction: ' + expression)

result = {
    'scope': 'static package-schema, script-path, and captured-native audit; no save operation',
    'installedPackageSha256': schema['packageSha256'], 'nativeCaptureSha256': image_hash,
    'nativeRules': rules, 'automaticWeaponFields': copied,
    'manualWeaponFields': ['m_eSophistication', 'm_aSlotSpec and nested xmod save objects', 'OwnerClass', 'OwnerName'],
    'inventoryAndQuickslotLoad': 'LoadGameItem(ID, sophistication, manufacturer), then ReadSaveObject; appearance is reconstructed from item tables',
    'routeStateFieldsTransient': all(x['transient'] and not x['bioSave'] for x in schema['routeState']['fields']),
    'cheatModeReferenceTransient': all(x['transient'] and not x['bioSave'] for x in schema['cheatManagerOwnFields']),
    'privateAppearanceInAuditedSaveSchemas': False,
    'nativeOwnerInfo': {'entryRva': '0xce950', 'classStoredFromSource': '0xce981..0xce985',
                        'outerTraversal': '0xce9e4 / 0xced1c', 'ownerNameAssignment': '0xced29',
                        'routeChangesItemClassOrOuter': False},
    'limits': ['Native capture is build-specific; this does not execute the game serializer.',
               'Duplicate RF_Transient, loaded-file contents, game restart, and full save/load behavior are not runtime-validated.',
               'A disposable new save is required for the eventual runtime gate; preserve existing saves.'],
    'gameOrSaveFilesWritten': False, 'runtimeSaveLoadTested': False,
}
(REPORTS / 'persistence-audit.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
print('PERSISTENCE_STATIC_AUDIT_OK: 3 copied weapon fields; no private appearance in 5 save schemas')
