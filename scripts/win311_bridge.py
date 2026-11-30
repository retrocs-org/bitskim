"""Opt-in bridge using the user's existing shared, signed vmnet helper."""
import json
import os
from pathlib import Path
import re
import select
import signal
import socket
import subprocess
import uuid

def _stop(process):
    if process is not None and process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=4)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()

def launch_bridge(root, interface, lock, config=None, timeout=None):
    if not re.fullmatch(r'en\d+', interface):
        raise ValueError('Choose a network interface such as en0')
    tools = Path.home()/'Development/tools'
    helper = tools/'amiga/vmnet-helper-0.13.0/bin/vmnet-helper'
    emulator = tools/'msdos/bin/dosbox-x-vmnet'
    if not helper.is_file() or not emulator.is_file():
        raise RuntimeError('Existing shared vmnet helper and DOSBox-X bridge build are required; see docs/WINDOWS16.md')
    settings=(root/'drive/WINDOWS/SYSTEM.INI').read_text(encoding='latin1')
    for name in ('FileSharing','PrintSharing','EnableSharing'):
        values=re.findall(r'^\s*'+name+r'\s*=([^\r\n]*)',settings,re.I|re.M)
        if not values or any(value.strip().lower()!='no' for value in values):
            raise RuntimeError('Bridge refused: confirm Windows file/printer sharing is disabled in the isolated guest')
    config = config or root/'config/win311.conf'
    overlay = root/'config/bridge-test.conf'
    overlay.write_text('[ne2000]\nbackend=vmnet\n')
    interface_id = uuid.uuid5(uuid.NAMESPACE_URL, str(root)+'#bitskim-win311/'+interface)
    def terminated(_signum, _frame):
        raise SystemExit(143)
    previous = signal.signal(signal.SIGTERM, terminated)
    child = relay = None
    # The parent retains the guest lock; it is not inherited by helper children.
    guest, peer = socket.socketpair(socket.AF_UNIX, socket.SOCK_DGRAM)
    try:
        with guest, peer:
            relay = subprocess.Popen([str(helper),'--operation-mode','bridged',
                '--shared-interface',interface,'--interface-id',str(interface_id),
                '--fd',str(peer.fileno())],pass_fds=(peer.fileno(),),stdout=subprocess.PIPE)
            peer.close()
            if not select.select([relay.stdout],[],[],10)[0]:
                raise RuntimeError('Timed out opening the existing vmnet bridge')
            status = json.loads(relay.stdout.readline(4096))
            mac = status.get('vmnet_mac_address')
            if not isinstance(mac,str) or not re.fullmatch(r'(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}',mac):
                raise RuntimeError('The vmnet helper did not return a valid guest MAC address')
            (root/'logs/bridge-test.json').write_text(json.dumps({'interface':interface,'mac':mac,'config':str(config)},indent=2)+'\n')
            print('Starting isolated Windows 3.11 on the existing '+interface+' Wi-Fi bridge; file/printer sharing must remain disabled.',flush=True)
            child = subprocess.Popen([str(emulator),'-nopromptfolder','-defaultdir',str(root),
                '-fastlaunch','-conf',str(config),'-conf',str(overlay),'-set','macaddr='+mac],
                cwd=root,pass_fds=(guest.fileno(),),env=dict(os.environ,DOSBOX_X_VMNET_FD=str(guest.fileno())))
            guest.close()
            return child.wait(timeout=timeout)
    finally:
        _stop(child)
        if relay is not None:
            _stop(relay)
            relay.stdout.close()
        signal.signal(signal.SIGTERM, previous)
