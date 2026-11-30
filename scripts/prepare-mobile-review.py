#!/usr/bin/env python3
"""Create synthetic provider/lifecycle fixtures, or verify a received copy."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

def inventory(root):
    result={}
    for path in sorted(root.rglob('*')):
        if path.is_symlink():raise ValueError('Review trees must not contain links')
        name=path.relative_to(root).as_posix()
        if path.is_dir():result[name+'/']={'directory':True}
        elif path.is_file():
            h=hashlib.sha256()
            with path.open('rb') as source:
                for block in iter(lambda:source.read(1024*1024),b''):h.update(block)
            result[name]={'bytes':path.stat().st_size,'sha256':h.hexdigest()}
        else:raise ValueError('Unexpected special file')
    return result
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('directory',type=Path,help='New kit directory; never replaces an existing directory')
    p.add_argument('--large-mib',type=int,default=16)
    p.add_argument('--verify',type=Path,help='Received Payload folder to compare with this kit')
    a=p.parse_args()
    if a.verify:
        expected=json.loads((a.directory/'manifest.json').read_text())['files']
        actual=inventory(a.verify)
        if expected!=actual:raise ValueError('Received structure or SHA-256 differs from the synthetic source manifest')
        print('PASS every received file hash, length and directory matches');return
    if not 1<=a.large_mib<=512:p.error('--large-mib must be 1..512')
    a.directory.mkdir(parents=True,exist_ok=False)
    payload=a.directory/'Payload';(payload/'Nested/Empty').mkdir(parents=True)
    (payload/'zero.txt').write_bytes(b'')
    (payload/'Native-file.txt').write_text('BitSkim synthetic physical-device review. No private data.\n')
    (payload/'Nested'/'Unicode-å-λ.txt').write_text('Unicode provider fixture\n',encoding='utf-8')
    (payload/'Nested'/'binary.bin').write_bytes(bytes(range(256))*257)
    with (payload/'background.bin').open('wb') as file:
        for _ in range(a.large_mib):file.write(bytes(range(256))*4096)
    (a.directory/'manifest.json').write_text(json.dumps({'purpose':'synthetic test data only','files':inventory(payload)},indent=2,ensure_ascii=False)+'\n')
    cases=['local-file','local-folder','cloud-online','cloud-download-on-demand','cloud-offline','provider-access-revoked','background-during-staging','background-during-send','background-during-receive','lock-unlock','force-stop-and-reopen','local-network-denied-then-allowed','export-cancel-and-success','originals-unchanged']
    results={'status':'not_run','device':None,'os':None,'build_id':None,'provider_app_version':None,'cases':{name:{'status':'not_run','evidence':None} for name in cases}}
    (a.directory/'results-template.json').write_text(json.dumps(results,indent=2)+'\n')
    (a.directory/'README.txt').write_text('Synthetic BitSkim device review kit. Upload only Payload to a test provider folder if desired. Keep manifest.json outside Payload. Record physical device, OS, build ID and provider version in a copy of results-template.json. See docs/MOBILE-DEVICE-REVIEW.md. Generating this kit does not run or pass any device/provider tests.\n')
    print('Prepared synthetic fixtures:',a.directory)
if __name__=='__main__':
    try:main()
    except (OSError,ValueError,KeyError) as error:sys.exit(str(error))
