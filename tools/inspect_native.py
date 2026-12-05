"""Read-only native registration lookup; writes evidence only when redirected by the caller."""
import hashlib
import json
import pathlib
import re
import struct
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / 'work/pydeps'))
import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_64

path = pathlib.Path(sys.argv[1])
data = path.read_bytes()
pe = pefile.PE(data=data)
mapped = path.name.endswith('.mapped.bin')
base = int(json.loads(path.with_suffix('.json').read_text(encoding='utf-8-sig'))['imageBase'], 16) if mapped else pe.OPTIONAL_HEADER.ImageBase
def rva_of(offset):
    return offset if mapped else pe.get_rva_from_offset(offset)
def read_rva(rva, size):
    return data[rva:rva+size] if mapped else pe.get_data(rva, size)
md = Cs(CS_ARCH_X86, CS_MODE_64)
print('sha256', hashlib.sha256(data).hexdigest(), 'imagebase', hex(base))
for term in ([] if len(sys.argv)>2 and sys.argv[2].startswith('0x') else sys.argv[2:]):
    for match in re.finditer(re.escape(term.encode('utf-16le') + b'\0\0')+b'|'+re.escape(term.encode()+b'\0'), data):
        rva = rva_of(match.start())
        print('STRING', term, hex(rva))
        text_section = next(s for s in pe.sections if s.Name.rstrip(b'\0') == b'.text')
        for ref in re.finditer(rb'[\x48\x4c]\x8d[\x05\x0d\x15\x1d\x25\x2d\x35\x3d]....', read_rva(text_section.VirtualAddress,text_section.Misc_VirtualSize), re.DOTALL):
            address = text_section.VirtualAddress + ref.start()
            dest = address + 7 + int.from_bytes(ref.group()[3:7], 'little', signed=True)
            if abs(dest-rva)>24: continue
            print('RIP_REFERENCE', hex(address), 'destination', hex(dest))
            for ins in md.disasm(read_rva(max(0,address-16), 112), base+max(0,address-16)):
                print(hex(ins.address-base), ins.mnemonic, ins.op_str)
        for ref in re.finditer(re.escape(struct.pack('<Q', base+rva)), data):
            print('POINTER_REFERENCE', hex(rva_of(ref.start())), data[ref.start():ref.start()+32].hex())
            target = struct.unpack_from('<Q', data, ref.start()+8)[0] - base
            if 0 < target < pe.OPTIONAL_HEADER.SizeOfImage:
                print('FOLLOWING_POINTER', hex(target))
                for ins in md.disasm(read_rva(target, 240), base+target):
                    print(hex(ins.address-base), ins.mnemonic, ins.op_str)
                    if ins.mnemonic == 'ret': break
if len(sys.argv)>2 and sys.argv[2].startswith('0x'):
    rva = int(sys.argv[2], 16)
    for ins in md.disasm(read_rva(rva, int(sys.argv[3], 0) if len(sys.argv)>3 else 512), base+rva):
        print(hex(ins.address-base), ins.mnemonic, ins.op_str)
