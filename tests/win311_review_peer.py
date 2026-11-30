#!/usr/bin/env python3
"""Bounded host peer for prepare-win311-review.py's isolated native run."""
import hashlib,json,select,socket,struct,time,zlib
from pathlib import Path
from win311_peer import frame,read,hello,IDENTITY
ROOT=Path(__file__).resolve().parents[1]
manifest=json.loads((ROOT/'build/windows16-review/run.json').read_text());folder=Path(manifest['directory']);deadline=time.monotonic()+110
report=[]
def log(case,**fields):
 entry={'case':case,**fields};report.append(entry);print(json.dumps(entry),flush=True)
 (ROOT/'build/windows16-review/host-results.json').write_text(json.dumps(report,indent=2)+'\n')
def connect():
 while time.monotonic()<deadline:
  try:return socket.create_connection(('127.0.0.1',46441),timeout=2)
  except OSError:time.sleep(.3)
 raise TimeoutError('No native Win16 listener')
with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as udp:
 udp.bind(('127.0.0.1',0));udp.settimeout(.5)
 name,platform=b'Win311 native host',b'QA'
 packet=(b'BSKD\1\1'+IDENTITY+struct.pack('!HBB',46440,len(name),len(platform))+name+platform).ljust(160,b'\0')
 while time.monotonic()<deadline:
  udp.sendto(b'invalid discovery packet',('127.0.0.1',46442));udp.sendto(packet,('127.0.0.1',46442))
  try:
   reply,_=udp.recvfrom(512)
   assert reply[:6]==b'BSKD\1\2' and reply[6:22]==bytes.fromhex('74'*16)
   log('directed-UDP-discovery',native_reply=True,scope=manifest['discovery_scope']);break
  except socket.timeout:
   if (folder/'RESULT.TXT').exists() and 'PASS DIRECTED_UDP_DISCOVERY_CATALOGUE' in (folder/'RESULT.TXT').read_text():
    log('directed-UDP-discovery',native_catalogue=True,native_reply=False,scope=manifest['discovery_scope']);break
   continue
 else:raise TimeoutError('Native UDP discovery reply missing')
data=bytes(range(256))*256
for stage,name in enumerate(['ABCDEFGH.XYZ','CANCEL.DAT','DISKPRE.DAT','DISKFULL.DAT','AGAIN.TXT']):
 time.sleep(.8)
 with connect() as sock:
  sock.settimeout(30);peer=hello(sock);payload=b'' if stage==4 else data;encoded=name.encode('ascii')
  frame(sock,2,struct.pack('!IIH',0,len(payload),len(encoded))+encoded)
  kind,body=read(sock)
  if stage==2:
   assert kind==4,(kind,body);log('low-disk-preflight',declined=True);continue
  assert kind==3 and not body,(kind,body)
  terminal=None
  for at in range(0,len(payload),4096):
   try:frame(sock,5,payload[at:at+4096])
   except (BrokenPipeError,ConnectionResetError):break
   if stage in (1,3) and select.select([sock],[],[],.25)[0]:
    try:terminal=read(sock)
    except (RuntimeError,ConnectionResetError):
     if stage!=3:raise
     terminal=(0,b'closed after native storage failure')
    break
  if terminal is None:
   frame(sock,6,struct.pack('!I',zlib.crc32(payload)));terminal=read(sock)
  kind,body=terminal
  if stage==1:
   assert kind==8,(kind,body);assert not (folder/name).exists();log('active-cancel',cancel_frame=True,no_committed_destination=True)
  elif stage==3:
   assert kind in (0,9),(kind,body);log('disk-full-after-approval',error_frame=kind==9,connection_closed=kind==0,message=body.decode('ascii','replace'))
  else:
   assert kind==7 and not body,(kind,body)
   saved=(folder/name).read_bytes();assert saved==payload
   log('boundary-and-recovery-transfer' if stage==0 else 'empty-transfer-after-errors',bytes=len(saved),sha256=hashlib.sha256(saved).hexdigest(),disk_bytes_match=True)
end=time.monotonic()+15
while time.monotonic()<end:
 if (folder/'RESULT.TXT').exists() and 'NATIVE_ACCEPTANCE' in (folder/'RESULT.TXT').read_text():break
 time.sleep(.2)
native=(folder/'RESULT.TXT').read_text();print(native,flush=True);assert 'FAIL ' not in native and 'PASS NATIVE_ACCEPTANCE' in native
assert sorted(p.name for p in folder.iterdir())==['ABCDEFGH.XYZ','AGAIN.TXT','RESULT.TXT'],[p.name for p in folder.iterdir()]
log('native-results-and-partial-cleanup',all_passed=True,unexpected_files=False)
