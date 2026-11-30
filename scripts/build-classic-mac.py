#!/usr/bin/env python3
"""Build the source-only PowerPC Mac OS 8/9 single-file prototype."""
import argparse,hashlib,json,shutil,subprocess,sys,zipfile
from pathlib import Path
from archive_dates import PackageZipFile
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--tools',type=Path,default=Path.home()/'Development/tools/classic-mac');p.add_argument('--interfaces',type=Path);a=p.parse_args()
 tools=a.tools.expanduser().resolve();source=tools/'Retro68';chain=tools/'build/toolchain';headers=a.interfaces.expanduser().resolve() if a.interfaces else tools/'generated-mactcp/CIncludes'
 compiler=chain/'bin/powerpc-apple-macos-gcc';definition=source/'multiversal/defs/MacTCP.yaml'
 if not compiler.is_file():p.error('Prepare the shared compiler with python3 scripts/bootstrap-classic-mac.py')
 if not definition.is_file() and not a.interfaces:p.error('The shared Multiversal tree has no MacTCP definitions; supply compatible open interfaces with --interfaces')
 if not a.interfaces:
  subprocess.run(['ruby','make-multiverse.rb','-G','CIncludes','-o',str(headers.parent)],cwd=source/'multiversal',check=True)
 if not (headers/'Multiverse.h').is_file() or 'struct TCPiopb' not in (headers/'Multiverse.h').read_text():p.error('Expected generated Multiverse.h with MacTCP parameter blocks')
 version=(ROOT/'VERSION').read_text().strip();out=ROOT/'build/mac-classic'
 subprocess.run(['cmake','-S',str(ROOT/'clients/mac-classic'),'-B',str(out),'-DCMAKE_TOOLCHAIN_FILE='+str(chain/'powerpc-apple-macos/cmake/retroppc.toolchain.cmake'),'-DBITSKIM_CLASSIC_INTERFACES='+str(headers),'-DBITSKIM_VERSION='+version],check=True)
 subprocess.run(['cmake','--build',str(out),'-j4'],check=True)
 pef=(out/'BitSkimClassic.pef').read_bytes();binary=out/'BitSkimClassic.bin'
 if pef[:8]!=b'Joy!peff' or not binary.is_file():raise RuntimeError('Expected a real PowerPC PEF and MacBinary application')
 readme=out/'README.txt';readme.write_text('BitSkim '+version+' classic PowerPC prototype\n\nMac OS 8/9 with a MacTCP-compatible TCP/IP stack (including its compatibility driver). Native validation is pending. No released binary is advertised.\n\nDecode BitSkimClassic.bin with a MacBinary-aware tool to preserve the application resource fork, or mount BitSkimClassic.dsk. Open the app; enter the other client\'s IPv4 address and choose Send file, or choose Receive file to listen on TCP 46440. Cancel transfer or Command-period stops a pending operation.\n\nThis prototype sends one ASCII-named data-fork file at a time (up to 31 filename bytes and 2 GiB minus one byte). No discovery, folders, TLS, pairing, resumable transfer, resource forks or Finder metadata. Resource-fork sources are refused; encode them in an appropriate archive first. Receiving uses an exclusive temporary file, CRC32/readback checks and a non-replacing HFS rename. Existing destinations are preserved. Use only a trusted local network.\n\nSee docs/MAC-CLASSIC.md in the source for limits and outstanding native tests.\n')
 manifest={'version':version,'kind':'prototype','native_validation':'pending','pef_sha256':hashlib.sha256(pef).hexdigest(),'macbinary_sha256':hashlib.sha256(binary.read_bytes()).hexdigest()}
 if definition.is_file():manifest['mactcp_definitions_sha256']=hashlib.sha256(definition.read_bytes()).hexdigest()
 (out/'build.json').write_text(json.dumps(manifest,indent=2)+'\n')
 files=[binary,out/'BitSkimClassic.dsk',readme,out/'build.json',ROOT/'LICENSE.md',ROOT/'THIRD-PARTY-NOTICES.MD',ROOT/'assets/licenses/MULTIVERSAL-MIT']
 for name in ['COPYING','COPYING.RUNTIME']:
  if not (source/name).is_file():raise RuntimeError('Missing toolchain runtime license: '+name)
  destination=out/('Retro68-'+name+'.txt');shutil.copyfile(source/name,destination);files.append(destination)
 archive=out/('BitSkim-'+version+'-MacOS8-9-PowerPC-Prototype.zip')
 with PackageZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
  for file in files:z.write(file,'BitSkimClassic/'+file.name)
 checksum=archive.with_name(archive.name+'.sha256');checksum.write_text(hashlib.sha256(archive.read_bytes()).hexdigest()+'  '+archive.name+'\n')
 shared=Path.home()/'Development/builds/BitSkim/MacClassic';shared.mkdir(parents=True,exist_ok=True)
 for file in [*files,archive,checksum]:shutil.copy2(file,shared/file.name)
 print('Built native PowerPC prototype: '+str(shared/archive.name));print('Native runtime validation remains pending; no publication performed.')
if __name__=='__main__':main()
