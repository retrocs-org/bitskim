"""Prepare an isolated local WfW guest; OS media never enters the repository."""
import fcntl
import json
import os
import plistlib
import shlex
import shutil
from pathlib import Path

DEFAULT = Path.home() / 'Development/tools/win311'
TEMPLATE = Path.home() / 'Development/tools/msdos/wfw/drive'

CONFIG = r'''[sdl]
autolock=false

[dosbox]
memsize=32
captures=logs

[dos]
ver=6.22
biosps2=true
hard drive data rate limit=0

[cpu]
core=normal
cputype=pentium
cycles=fixed 25000

[pci]
voodoo=false

[mixer]
nosound=true

[serial]
serial2=disabled

[ne2000]
ne2000=true
nicbase=300
nicirq=5
macaddr=AC:DE:48:B5:03:11
backend=slirp

[ethernet, slirp]
restricted=false
disable_host_loopback=false

[autoexec]
@echo off
mount C drive
mount D share
C:
set PATH=D:\;C:\WINDOWS;Z:\
set TEMP=C:\WINDOWS\TEMP
DEVICE C:\WINDOWS\IFSHLP.SYS
C:\WINDOWS\NET START
C:\WINDOWS\WIN.COM D:\BITSKIM.EXE
'''

def claim(root):
    root.mkdir(parents=True, exist_ok=True)
    lock = (root / 'guest.lock').open('a+')
    try:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        lock.close()
        raise SystemExit('The win311 guest is already running; close it before staging another build.')
    return lock

def prepare(root, source, repository):
    root, source = Path(root).expanduser().resolve(), Path(source).expanduser().resolve()
    for name in ['drive', 'share', 'logs', 'media', 'config', 'bin']:
        target = root / name
        if target.is_symlink():
            raise SystemExit('Refusing a symlinked guest directory: ' + str(target))
        target.mkdir(parents=True, exist_ok=True)
    required = ['WIN.COM', 'WINSOCK.DLL', 'SYSTEM/VTCP.386', 'SYSTEM/NE2000.386', 'IFSHLP.SYS']
    if not (root / 'drive/WINDOWS').exists():
        if not all((source / 'WINDOWS' / name).is_file() for name in required):
            raise SystemExit('Supply an installed WfW 3.11 drive with TCP/IP-32 using --from-dir. See docs/WINDOWS16.md.')
        for name in ['WINDOWS', 'TCP32']:
            if (source / name).is_dir():
                shutil.copytree(source / name, root / 'drive' / name,
                                ignore=shutil.ignore_patterns('*.PWL', '*.pwl', '*.SWP', '*.swp'))
    if not all((root / 'drive/WINDOWS' / name).is_file() for name in required):
        raise SystemExit('The existing guest is missing Windows/TCP-IP files; it was left unchanged.')
    (root / 'drive/WINDOWS/TEMP').mkdir(exist_ok=True)
    config = root / 'config/win311.conf'
    if not config.exists():
        config.write_text(CONFIG)
    installer = root / 'config/install.conf'
    if not installer.exists():
        installer.write_text(CONFIG.replace('WIN.COM D:\\BITSKIM.EXE','WIN.COM D:\\SETUP\\INSTALL.EXE /QA'))
    receive = root / 'config/receive-test.conf'
    if not receive.exists():
        receive.write_text('[ethernet, slirp]\ntcp_port_forwards=46441:46440\n')
    for name, data in [('EMPTY.TXT', b''), ('BINARY.DAT', bytes(range(256)) * 256)]:
        file = root / 'share' / name
        if not file.exists():
            file.write_bytes(data)
    launch = ['python3', str(repository / 'scripts/run-windows16.py'), '--environment', str(root)]
    launcher = root / 'bin/run'
    launcher.write_text('#!/bin/zsh\nexec ' + shlex.join(launch) + ' "$@"\n')
    launcher.chmod(0o755)
    app = root / 'Windows 3.11.app/Contents'
    (app / 'MacOS').mkdir(parents=True, exist_ok=True)
    (app / 'Info.plist').write_bytes(plistlib.dumps({
        'CFBundleIdentifier': 'org.bitskim.win311.qa', 'CFBundleName': 'Windows 3.11 QA',
        'CFBundleDisplayName': 'Windows 3.11 QA', 'CFBundleExecutable': 'win311',
        'CFBundlePackageType': 'APPL', 'CFBundleVersion': '1', 'NSHighResolutionCapable': True}))
    executable = app / 'MacOS/win311'
    executable.write_text('#!/bin/zsh\nexec ' + shlex.quote(str(launcher)) +
                          ' >>' + shlex.quote(str(root / 'logs/dosbox.log')) + ' 2>&1\n')
    executable.chmod(0o755)
    manifest = root / 'environment.json'
    info = json.loads(manifest.read_text()) if manifest.exists() else {}
    info.update(repository=str(repository), original_guest=str(source),
                network='SLIRP NAT; NE2000 I/O 0x300 IRQ5',
                receive_test='Optional host TCP46441 -> guest46440; DOSBox-X binds all host interfaces',
                media_in_repository=False)
    manifest.write_text(json.dumps(info, indent=2) + '\n')
    return root

def stage(root, repository):
    source = repository / 'build/windows16/BITSKIM.EXE'
    if not source.is_file():
        raise SystemExit('Build first: python3 scripts/build-windows16.py')
    temporary = root / 'share/BITSKIM.NEW'
    shutil.copy2(source, temporary)
    temporary.replace(root / 'share/BITSKIM.EXE')

def stage_installer(root, repository):
    source=repository/'build/windows16-installer'
    names=['INSTALL.EXE','FILES/BITSKIM.EXE','FILES/REMOVE.EXE','FILES/README.TXT','FILES/LICENSE.TXT','FILES/NOTICES.TXT']
    if not all((source/name).is_file() for name in names):
        raise SystemExit('Build setup first: python3 scripts/build-windows16-installer.py')
    for name in names:
        destination=root/'share/SETUP'/name
        destination.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(source/name,destination)

def launch(root, emulator, receive_test, lock, installer=False):
    os.chdir(root)
    # Keep the advisory lock across exec; both the app and CLI use this path.
    os.set_inheritable(lock.fileno(), True)
    args = [emulator, '-conf', str(root / ('config/install.conf' if installer else 'config/win311.conf'))]
    if receive_test:
        print('Receive test: host TCP46441 -> guest46440 while DOSBox-X is open; native approval remains required.', flush=True)
        args += ['-conf', str(root / 'config/receive-test.conf')]
    os.execv(emulator, args)
