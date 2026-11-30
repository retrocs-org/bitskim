#!/usr/bin/env python3
"""Build a Win16 installer, DOS cleanup helper and versioned Windows 3.x ZIP."""
import argparse
import hashlib
import importlib.util
import os
import platform
import re
import shutil
import struct
import subprocess
import sys
import time
import zipfile
import zlib
from pathlib import Path
from release_paths import output_dir
from build_provenance import begin, finish

ROOT = Path(__file__).resolve().parents[1]
NAMES = ['BITSKIM.EXE','SETUP.EXE','REMOVE.EXE','README.TXT','LICENSE.TXT','NOTICES.TXT']

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--watcom',type=Path,default=Path(os.environ.get('WATCOM', str(Path.home()/'Development/tools/msdos/toolchain/open-watcom'))))
    parser.add_argument('--environment',type=Path,default=Path.home()/'Development/tools/win311')
    parser.add_argument('--no-stage',action='store_true',help='Do not copy the unpacked installer to the local Win311 shared drive.')
    args=parser.parse_args()
    version=(ROOT/'VERSION').read_text().strip()
    if not re.fullmatch(r'\d+\.\d+(?:\.\d+){0,2}',version):parser.error('Windows version must contain two to four numeric components')
    tools=args.watcom.expanduser().resolve();bin=tools/('armo64' if platform.machine()=='arm64' else 'binl64')
    env=dict(os.environ,WATCOM=str(tools),INCLUDE=str(tools/'h/win')+':'+str(tools/'h'),PATH=str(bin)+os.pathsep+os.environ['PATH'])
    if not (bin/'wrc').is_file():parser.error('Install Open Watcom in shared tools or supply --watcom')
    subprocess.run([sys.executable,str(ROOT/'scripts/build-windows16.py'),'--watcom',str(tools)],cwd=ROOT,check=True)
    begin('setup-win16',ROOT)
    out=ROOT/'build/windows16-installer';out.mkdir(parents=True,exist_ok=True)
    payload=out/'FILES';payload.mkdir(exist_ok=True)
    (out/'version.h').write_text('#define INSTALL_VERSION "'+version+'"\n')
    def run(arguments):subprocess.run([str(x) for x in arguments],cwd=out,env=env,check=True)
    # Small-model real-mode DOS helper can remove the Win16 setup image only
    # after Windows has unloaded it; it accepts a fixed ownership manifest.
    run([bin/'wcl','-bt=dos','-l=dos','-0','-ms','-os','-k8192','-i='+str(out),'-i='+str(ROOT/'installers/windows16'),'-fe='+str(payload/'REMOVE.EXE'),ROOT/'installers/windows16/remove.c'])
    shutil.copy2(ROOT/'build/windows16/BITSKIM.EXE',payload/'BITSKIM.EXE')
    readme=f'''BitSkim {version} for Windows 3.1 / Windows for Workgroups 3.11

Development client: requires an installed Winsock 1.1 TCP/IP stack.
This is a genuine Win16 client and setup program. Win32s is not required.
Use a trusted local network: this client uses plaintext, ASCII DOS 8.3
filenames and files of at most 2 GiB minus one byte. TLS, pairing and
folder recovery are not offered by this client.

INSTALL
Unpack this entire ZIP with its FILES directory, then run INSTALL.EXE
from Windows Program Manager (File / Run). Choose an absolute DOS 8.3
folder, normally C:\\BITSKIM, and select Install / Update. Keep all files
together while running setup. The setup checks package CRCs, stages and
reads back the copies, then commits or restores the original files.
It adds BitSkim and Uninstall BitSkim to the BitSkim Program Manager group.

UPDATE
Close BitSkim first, run INSTALL.EXE from the newly extracted package,
and choose the existing folder. Only program files matching the old
ownership manifest can be replaced. Unknown or modified files are kept;
choose another folder if setup reports a conflict. Settings and received
files are preserved. No system DLLs or network settings are installed.

REMOVE
Close BitSkim, then use Uninstall BitSkim in Program Manager, or run the
installed SETUP.EXE /REMOVE. Confirm removal. A small DOS helper finishes
after the Windows setup image exits. Only matching owned program files
are deleted; modified files, settings and other files are kept. An empty
Program Manager group may remain. Do not delete INSTALL.DAT by hand.
The ownership manifest is for accidental-change protection, not a
cryptographic signature or authentication mechanism.

NETWORK
Default TCP and discovery UDP port: 46440. Both endpoints need BitSkim.
Under DOSBox-X SLIRP NAT, use a reachable host/manual IP; LAN broadcasts
do not cross NAT. Review remaining native validation limits in docs/
WINDOWS16.md before treating the port as release-validated.

Project: https://github.com/retrocs-org/bitskim
Website: https://bitskim.retrocs.org
Licence: MIT for BitSkim code; see LICENSE.TXT and NOTICES.TXT.
'''
    (payload/'README.TXT').write_bytes(readme.replace('\n','\r\n').encode('ascii'))
    shutil.copy2(ROOT/'LICENSE.md',payload/'LICENSE.TXT')
    shutil.copy2(ROOT/'THIRD-PARTY-NOTICES.MD',payload/'NOTICES.TXT')
    sizes=[];crcs=[]
    for name in NAMES:
        data=b'' if name=='SETUP.EXE' else (payload/name).read_bytes()
        sizes.append(len(data));crcs.append(zlib.crc32(data))
    (out/'payload.h').write_text('static const unsigned long payload_size[6]={'+','.join(str(n)+'UL' for n in sizes)+'};\nstatic const unsigned long payload_crc[6]={'+','.join('0x%08xUL'%n for n in crcs)+'};\n')
    run([bin/'wcl','-c','-bt=windows','-0','-ml','-zW','-os','-i='+str(out),'-i='+str(ROOT/'installers/windows16'),ROOT/'installers/windows16/setup.c'])
    link=out/'INSTALL.LNK';link.write_text('system windows\noption stack=32768\noption map=INSTALL.MAP\nname INSTALL.EXE\nfile setup.o\nlibrary ddeml.lib\n')
    run([bin/'wlink','@'+str(link)])
    from win16_resources import bind_resources
    bind_resources(ROOT,bin,env,out,out/'INSTALL.EXE',version,'BitSkim Windows 3.x Setup')
    spec=importlib.util.spec_from_file_location('build_win16',ROOT/'scripts/build-windows16.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    module.check_image(out/'INSTALL.EXE',extra_imports={'DDEML'})
    now=time.time()
    outputs=output_dir(ROOT);outputs.mkdir(exist_ok=True)
    archive=outputs/('BitSkim-'+version+'-Windows3x-Setup.zip')
    files=[out/'INSTALL.EXE']+[payload/name for name in NAMES if name!='SETUP.EXE']
    with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as package:
        for file in files:
            os.utime(file,(now,now));relative=file.relative_to(out)
            package.write(file,'BitSkim/'+str(relative))
    digest=hashlib.sha256(archive.read_bytes()).hexdigest()
    archive.with_name(archive.name+'.sha256').write_text(digest+'  '+archive.name+'\n')
    finish('setup-win16',ROOT)
    builds=Path.home()/'Development/builds/BitSkim/Windows3x';builds.mkdir(parents=True,exist_ok=True)
    for file in files:
        destination=builds/file.relative_to(out);destination.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(file,destination)
    shutil.copy2(archive,builds/archive.name);shutil.copy2(archive.with_name(archive.name+'.sha256'),builds/(archive.name+'.sha256'))
    if not args.no_stage:
        from win311_environment import claim,stage_installer
        try:
            root=args.environment.expanduser().resolve()
            lock=claim(root)
        except SystemExit:
            print('Guest is running; shared-drive staging skipped. The ZIP and shared builds copy are ready.')
        else:
            with lock:stage_installer(root,ROOT)
            print('Staged native setup: '+str(root/'share/SETUP/INSTALL.EXE'))
    print('Built '+str(archive))
    print('Unpacked installer: '+str(builds/'INSTALL.EXE'))

if __name__=='__main__':main()
