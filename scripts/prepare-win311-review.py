#!/usr/bin/env python3
"""Build/stage isolated native Win16 failure tests or opt-in bridged discovery."""
import argparse, hashlib, json, os, platform, shutil, subprocess, sys, uuid
from pathlib import Path
from win311_environment import DEFAULT, claim
from win311_bridge import launch_bridge
ROOT=Path(__file__).resolve().parents[1]

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',action='store_true')
    parser.add_argument('--bridge',metavar='enN',help='Use the existing shared vmnet helper for LAN discovery instead of NAT failure tests.')
    args=parser.parse_args()
    root=DEFAULT
    lock=claim(root)
    subprocess.run([sys.executable,str(ROOT/'scripts/build-windows16.py')],cwd=ROOT,check=True)
    tools=Path(os.environ.get('WATCOM',str(Path.home()/'Development/tools/msdos/toolchain/open-watcom')))
    bins=tools/('armo64' if platform.machine()=='arm64' else 'binl64')
    out=ROOT/'build/windows16-review'
    out.mkdir(parents=True,exist_ok=True)
    unit='win311_lan' if args.bridge else 'win311_native'
    env=dict(os.environ,WATCOM=str(tools),INCLUDE=str(tools/'h/win')+':'+str(tools/'h'),PATH=str(bins)+os.pathsep+os.environ['PATH'])
    subprocess.run([str(bins/'wcl'),'-c','-bt=windows','-0','-ml','-zW','-os','-dBS_WIN16','-i='+str(ROOT/'core'),str(ROOT/'tests'/(unit+'.c'))],cwd=out,env=env,check=True)
    for name in ['platform.o','bitskim.o']:
        shutil.copyfile(ROOT/'build/windows16'/name,out/name)
    link=out/'QA.LNK'
    link.write_text('system windows\noption stack=32768\noption heapsize=4096\nname NATIVEQA.EXE\nfile '+unit+'.o,platform.o,bitskim.o\nlibrary winsock.lib,commdlg.lib\n')
    subprocess.run([str(bins/'wlink'),'@'+str(link)],cwd=out,env=env,check=True)
    run='Q'+uuid.uuid4().hex[:7].upper()
    folder=root/'share'/run
    folder.mkdir()
    shutil.copyfile(out/'NATIVEQA.EXE',root/'share/NATIVEQA.EXE')
    startup=''
    image=None
    if not args.bridge:
        image=root/'media'/('qa-'+run+'.img')
        subprocess.run(['mformat','-C','-i',str(image),'-f','1440','::'],check=True)
        for name,data in [('BITSKIM.QA',b'BitSkim private FAT fixture'),('KEEP.TXT',b'BitSkim disk-full QA sentinel: keep these bytes.\n')]:
            file=out/name
            file.write_bytes(data)
            subprocess.run(['mcopy','-i',str(image),str(file),'::'+name],check=True)
        startup='imgmount A "'+str(image)+'" -t floppy\n'
    config=(root/'config/win311.conf').read_text().replace('C:\\WINDOWS\\WIN.COM D:\\BITSKIM.EXE',startup+'C:\\WINDOWS\\WIN.COM D:\\NATIVEQA.EXE '+run+'\nexit')
    assert 'NATIVEQA.EXE' in config
    config=config.replace('hard drive data rate limit=0','hard drive data rate limit=0\nfloppy drive data rate limit=0')
    if not args.bridge:
        config=config.replace('[autoexec]','[ethernet, slirp]\ntcp_port_forwards=46441:46440\nudp_port_forwards=46442:46440\n\n[autoexec]')
    path=root/'config/native-review.conf'
    path.write_text(config)
    manifest={'directory':str(folder),'fat_image':str(image) if image else None,'config':str(path),'network':'bridge' if args.bridge else 'NAT','interface':args.bridge,'client_exe_sha256':hashlib.sha256((ROOT/'build/windows16/BITSKIM.EXE').read_bytes()).hexdigest(),'native_qa_sha256':hashlib.sha256((out/'NATIVEQA.EXE').read_bytes()).hexdigest(),'discovery_scope':'LAN broadcasts through existing vmnet bridge' if args.bridge else 'Directed UDP through SLIRP NAT'}
    (out/'run.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(json.dumps(manifest),flush=True)
    if args.run:
        if args.bridge:
            return launch_bridge(root,args.bridge,lock,config=path,timeout=180)
        os.set_inheritable(lock.fileno(),True)
        os.chdir(root)
        os.execv(shutil.which('dosbox-x'),['dosbox-x','-conf',str(path)])
    return 0

if __name__=='__main__':
    raise SystemExit(main())
