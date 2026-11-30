#!/usr/bin/env python3
"""Build and inspect a genuine Win16 NE image using shared Open Watcom."""
import argparse
import os
import platform
import struct
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STACK_BYTES = 32768

def check_image(path, extra_imports=()):
    data = Path(path).read_bytes()
    if len(data) < 64 or data[:2] != b'MZ':
        raise ValueError('Expected a Win16 MZ/NE executable')
    offset = struct.unpack_from('<I', data, 0x3c)[0]
    if offset + 64 > len(data) or data[offset:offset + 2] != b'NE':
        raise ValueError('Expected a genuine Win16 NE executable')
    stack = struct.unpack_from('<H', data, offset + 0x12)[0]
    if stack < STACK_BYTES:
        raise ValueError('Win16 stack too small: %d; need %d bytes' % (stack, STACK_BYTES))
    modules = []
    count = struct.unpack_from('<H', data, offset + 0x1e)[0]
    refs = offset + struct.unpack_from('<H', data, offset + 0x28)[0]
    names = offset + struct.unpack_from('<H', data, offset + 0x2a)[0]
    for i in range(count):
        at = names + struct.unpack_from('<H', data, refs + i * 2)[0]
        modules.append(data[at + 1:at + 1 + data[at]].decode('ascii'))
    allowed = {'KERNEL', 'USER', 'GDI', 'WINSOCK', 'COMMDLG', 'KEYBOARD', 'SOUND', 'SYSTEM'}
    allowed.update(extra_imports)
    if any(name.upper() not in allowed for name in modules):
        raise ValueError('Unexpected Win16 imports: ' + repr(modules))
    return stack, modules

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--watcom', default=os.environ.get('WATCOM', str(Path.home() / 'Development/tools/msdos/toolchain/open-watcom')))
    args = parser.parse_args()
    tools = Path(args.watcom).resolve()
    binaries = tools / ('armo64' if platform.machine() == 'arm64' else 'binl64')
    if not (binaries / 'wcl').is_file():
        parser.error('Install Open Watcom in the shared tools directory or set --watcom')
    from build_provenance import begin, finish
    begin('windows16', ROOT)
    identity = ROOT/'build/generated/build-id.h'
    out = ROOT / 'build/windows16'
    out.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, WATCOM=str(tools), INCLUDE=str(tools / 'h/win') + ':' + str(tools / 'h'), PATH=str(binaries) + os.pathsep + os.environ['PATH'])
    # Separate function segments keep the growing core within Win16 code limits.
    # Compile separately: wcl writes -k before "system windows", whose preset
    # silently replaces it with 8 KB. Keep stack checking enabled as well.
    subprocess.run([str(binaries / 'wcl'), '-c', '-bt=windows', '-0', '-ml', '-zW', '-zm', '-os', '-fi=' + str(identity), '-dBS_WIN16', '-i=' + str(ROOT / 'core'), *[str(ROOT / name) for name in ('clients/windows16/main.c', 'clients/windows16/platform.c', 'core/bitskim.c')]], cwd=out, env=env, check=True)
    directives = out / 'BITSKIM.LNK'
    directives.write_text('system windows\noption stack=%d\noption heapsize=8192\noption map=BITSKIM.MAP\nname BITSKIM.EXE\nfile main.o,platform.o,bitskim.o\nlibrary winsock.lib,commdlg.lib\n' % STACK_BYTES)
    subprocess.run([str(binaries / 'wlink'), '@' + str(directives)], cwd=out, env=env, check=True)
    image = out / 'BITSKIM.EXE'
    from win16_resources import bind_resources
    bind_resources(ROOT,binaries,env,out,image,(ROOT/'VERSION').read_text().strip(),'BitSkim for Windows 3.x')
    stack, modules = check_image(image)
    finish('windows16', ROOT)
    print('Imports: ' + ', '.join(modules))
    print('PASS Win16 NE, 8086 large model, %d-byte stack, Winsock 1.1 (native acceptance tracked separately)' % stack)
    print(image)

if __name__ == '__main__':
    main()
