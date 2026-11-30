#!/usr/bin/env python3
"""Stage an isolated native archive test, or verify its LHa/OLHa results."""
import argparse
import datetime
import hashlib
import json
from pathlib import Path
import re
import shutil
import sys
import amiga_release

ROOT=Path(__file__).resolve().parents[1]
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def check(root):
    record=json.loads((root/'manifest.json').read_text())
    archive=root/'current'/record['archive']
    if digest(archive)!=record['archive_sha256']:raise RuntimeError('QA archive changed')
    if digest(root/'tools/olha_000')!=record['olha_sha256']:raise RuntimeError('QA OLHa binary changed')
    if not (root/'current/finished.txt').is_file():raise RuntimeError('Native run has not finished')
    results={}
    for reader in ('classic','olha'):
        for action in ('test','extract'):
            rc=(root/'current'/f'{reader}-{action}.rc').read_text().strip()
            if rc!='0':raise RuntimeError(f'{reader} {action} returned {rc}; inspect its log')
        destination=root/'current'/reader
        if any(p.is_symlink() for p in destination.rglob('*')):raise RuntimeError('Unexpected extracted link')
        actual={p.relative_to(destination).as_posix():digest(p) for p in destination.rglob('*') if p.is_file()}
        if actual!=record['files']:raise RuntimeError(reader+' extracted inventory or bytes differ')
        results[reader]={'files':len(actual),'sha256_matches':True,'test_exit':0,'extract_exit':0}
    (root/'verified.json').write_text(json.dumps({'version':record['version'],'archive_sha256':record['archive_sha256'],'native_readers':results},indent=2)+'\n')
    print(f"PASS native LHa and OLHa: {len(record['files'])} files each, every SHA-256 matches")
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--check',type=Path)
    p.add_argument('--builds',type=Path,default=Path.home()/'Development/builds')
    p.add_argument('--olha',type=Path)
    a=p.parse_args()
    if a.check:check(a.check);return
    if not a.olha or not a.olha.is_file():p.error('--olha must name the existing OLHa 0.4.4 Amiga 68000 binary')
    root=a.builds/'BitSkim/QA'/('LHA-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S'))
    relative=root.relative_to(a.builds)
    if any(not re.fullmatch(r'[A-Za-z0-9._-]+',v) for v in relative.parts):p.error('QA paths must be safe Amiga shell path components')
    root.mkdir(parents=True,exist_ok=False);(root/'current').mkdir();(root/'tools').mkdir()
    shutil.copy2(a.olha,root/'tools/olha_000')
    if a.olha.with_name('README').is_file():shutil.copy2(a.olha.with_name('README'),root/'tools/OLHa-README')
    version=(ROOT/'VERSION').read_text().strip();name='BitSkim-'+version+'.lha'
    archive=amiga_release.write_lha(root/'current'/name)
    record={'version':version,'archive':name,'archive_sha256':digest(archive),'olha_sha256':digest(root/'tools/olha_000'),'files':{name:digest(path) for name,path in amiga_release.payload().items()}}
    (root/'manifest.json').write_text(json.dumps(record,indent=2)+'\n')
    base='Builds:'+relative.as_posix();current=base+'/current';tool=base+'/tools/olha_000'
    lines=['FailAt 32767','Date >'+current+'/guest-date.txt','Version C:lha FULL >'+current+'/lha-version.txt','Version '+tool+' FULL >'+current+'/olha-version.txt']
    for label,reader in [('classic','C:lha'),('olha',tool)]:
        lines+=['MakeDir '+current+'/'+label,'CD '+current+'/'+label]
        for action,option in [('test','t'),('extract','x')]:
            lines+=[reader+' '+option+' '+current+'/'+name+' >'+current+'/'+label+'-'+action+'.log','Echo >'+current+'/'+label+'-'+action+'.rc $RC']
    lines+=['CD SYS:','Echo >'+current+'/finished.txt "Native archive checks finished"']
    (root/'Run').write_text('\n'.join(lines)+'\n')
    print('Staged:',root);print('In the existing Workbench Shell: Execute '+base+'/Run')
if __name__=='__main__':
    try:main()
    except (RuntimeError,OSError,ValueError) as error:sys.exit(str(error))
