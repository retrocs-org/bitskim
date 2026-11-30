#!/usr/bin/env python3
"""Compile the open MacTCP declarations and PowerPC ABI checks; no native test."""
import argparse, subprocess
from pathlib import Path

def main():
    root = Path.home() / 'Development/tools/classic-mac'
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--toolchain', type=Path, default=root/'build/toolchain')
    parser.add_argument('--interfaces', type=Path)
    args = parser.parse_args()
    compiler = args.toolchain.expanduser().resolve()/'bin/powerpc-apple-macos-gcc'
    if not compiler.is_file():
        parser.error('Build shared Retro68 first: python3 scripts/bootstrap-classic-mac.py')
    headers = args.interfaces.expanduser().resolve() if args.interfaces else root/'generated-mactcp/CIncludes'
    if not args.interfaces:
        source = root/'Retro68/multiversal'
        if not (source/'defs/MacTCP.yaml').is_file():
            parser.error('The shared Multiversal checkout lacks MacTCP definitions')
        subprocess.run(['ruby','make-multiverse.rb','-G','CIncludes','-o',str(headers.parent)],cwd=source,check=True)
    if not (headers/'Multiverse.h').is_file():
        parser.error('Expected generated MacTCP declarations in Multiverse.h')
    code = """#include <stddef.h>
#include <Multiverse.h>
typedef char result_offset[(offsetof(TCPiopb,ioResult)==16)?1:-1];
typedef char params_offset[(offsetof(TCPiopb,csParam)==32)?1:-1];
typedef char block_size[(sizeof(TCPiopb)==102)?1:-1];
int check(void){TCPiopb p; p.csCode=TCPCreate; return p.csCode;}
"""
    subprocess.run([str(compiler),'-x','c','-Wall','-Wextra','-Werror','-I'+str(headers),'-fsyntax-only','-'],input=code,text=True,check=True)
    print('PASS: PowerPC MacTCP declarations and parameter-block ABI assertions')
    print('Native driver, TCP and HFS validation remains pending. Build with python3 scripts/build-classic-mac.py')

if __name__ == '__main__':
    main()
