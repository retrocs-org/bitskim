#!/usr/bin/env python3
"""Build/stage/run BitSkim in the isolated DOSBox-X Windows 3.11 guest."""
import argparse
import shutil
import subprocess
import sys
from pathlib import Path
from win311_environment import DEFAULT, claim, launch, stage, stage_installer
from win311_bridge import launch_bridge

ROOT = Path(__file__).resolve().parents[1]

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--environment', type=Path, default=DEFAULT)
    parser.add_argument('--installer',action='store_true',help='Run native setup in the isolated C:\\BSKQA test folder.')
    parser.add_argument('--build', action='store_true')
    parser.add_argument('--stage-only', action='store_true')
    network=parser.add_mutually_exclusive_group()
    network.add_argument('--bridge',metavar='enN',help='Use the existing shared vmnet bridge; the normal default remains NAT.')
    network.add_argument('--receive-test', action='store_true', help='Temporarily forward host TCP46441 to the guest (all host interfaces).')
    args = parser.parse_args()
    emulator = shutil.which('dosbox-x')
    if not emulator:
        parser.error('Install the emulator with: brew install dosbox-x')
    root = args.environment.expanduser().resolve()
    if not (root / 'config/win311.conf').is_file():
        parser.error('Prepare the guest first: python3 scripts/bootstrap-win311.py')
    lock = claim(root)
    if args.build:
        subprocess.run([sys.executable, str(ROOT / ('scripts/build-windows16-installer.py' if args.installer else 'scripts/build-windows16.py'))]+(['--no-stage'] if args.installer else []), cwd=ROOT, check=True)
    if args.installer:stage_installer(root, ROOT)
    else:stage(root, ROOT)
    if args.stage_only:
        print('Staged ' + str(root / ('share/SETUP/INSTALL.EXE' if args.installer else 'share/BITSKIM.EXE')))
        return
    if args.bridge:
        return launch_bridge(root,args.bridge,lock,config=root/('config/install.conf' if args.installer else 'config/win311.conf'))
    launch(root, emulator, args.receive_test, lock, args.installer)

if __name__ == '__main__':
    raise SystemExit(main())
