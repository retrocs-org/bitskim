#!/usr/bin/env python3
"""Synthetic file exchange with the isolated, explicitly bridged Win16 guest."""
import argparse,hashlib,ipaddress,json,re,socket,struct,subprocess,threading,time,zlib
from pathlib import Path
from win311_peer import frame,read,IDENTITY
ROOT=Path(__file__).resolve().parents[1]
def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--interface',default='en0');args=parser.parse_args()
 if not re.fullmatch(r'en\d+',args.interface):parser.error('Choose an enN interface')
 info=subprocess.check_output(['/sbin/ifconfig',args.interface],text=True)
 address=re.search(r'\binet (\d+\.\d+\.\d+\.\d+) netmask (0x[0-9a-f]+) broadcast (\d+\.\d+\.\d+\.\d+)',info)
 if not address:parser.error('Interface has no active IPv4 broadcast address')
 host,mask,broadcast=address.groups();network=ipaddress.IPv4Network((host,str(ipaddress.IPv4Address(int(mask,16)))),strict=False)
 manifest=json.loads((ROOT/'build/windows16-review/run.json').read_text());assert manifest.get('network')=='bridge'
 folder=Path(manifest['directory']);records=[];guest={};stop=threading.Event();deadline=time.monotonic()+100
 def record(case,**fields):
  entry={'case':case,**fields};records.append(entry);(ROOT/'build/windows16-review/host-results.json').write_text(json.dumps(records,indent=2)+'\n');print(json.dumps(entry),flush=True)
 with socket.socket() as server,socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as udp:
  server.bind((host,0));server.listen(1);server.settimeout(80);port=server.getsockname()[1]
  udp.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
  if hasattr(socket,'SO_REUSEPORT'):udp.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEPORT,1)
  udp.setsockopt(socket.SOL_SOCKET,socket.SO_BROADCAST,1);udp.bind(('',46440));udp.settimeout(.2)
  name,platform=b'Win311 bridge host',b'QA';packet=(b'BSKD\1\1'+IDENTITY+struct.pack('!HBB',port,len(name),len(platform))+name+platform).ljust(160,b'\0')
  def hello(sock):
   frame(sock,1,IDENTITY+struct.pack('!HBB',port,len(name),len(platform))+name+platform)
   kind,body=read(sock)
   assert kind==1 and len(body)>=20 and body[:16]==bytes.fromhex('74'*16) and len(body)==20+body[18]+body[19]
   return body[20:20+body[18]].decode('ascii','replace')
  def discovery():
   sent=0
   while not stop.is_set() and time.monotonic()<deadline:
    if time.monotonic()-sent>=1:udp.sendto(packet,(broadcast,46440));sent=time.monotonic()
    try:data,source=udp.recvfrom(512)
    except socket.timeout:continue
    if len(data)<26 or data[:5]!=b'BSKD\1' or data[6:22]!=bytes.fromhex('74'*16):continue
    if ipaddress.IPv4Address(source[0]) not in network or source[0]==host:continue
    guest.update(address=source[0],port=struct.unpack('!H',data[22:24])[0],broadcast=guest.get('broadcast',False) or data[5]==1)
  thread=threading.Thread(target=discovery,daemon=True);thread.start()
  try:
   connection,source=server.accept()
   with connection as sock:
    sock.settimeout(20);peer=hello(sock);kind,offer=read(sock);assert kind==2
    high,total,length=struct.unpack('!IIH',offer[:10]);expected=b'BitSkim Win16 bridged discovery fixture\n'
    assert not high and total==len(expected) and offer[10:]==b'LANQA.TXT' and length==9
    frame(sock,3);data=bytearray()
    while True:
     kind,payload=read(sock)
     if kind==5:assert len(data)+len(payload)<=len(expected);data.extend(payload)
     else:
      assert kind==6 and payload==struct.pack('!I',zlib.crc32(data));break
    assert bytes(data)==expected;frame(sock,7)
    record('native-send-to-discovered-host',peer=peer,bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),fixture_match=True)
   end=time.monotonic()+8
   while time.monotonic()<end and not guest.get('broadcast'):time.sleep(.1)
   assert guest.get('broadcast') and guest['address']==source[0] and guest['port']==46440,guest
   record('native-LAN-broadcast',received=True,interface=args.interface,guest=guest['address'],broadcast=broadcast)
   time.sleep(.5)
   with socket.create_connection((guest['address'],guest['port']),timeout=10) as sock:
    sock.settimeout(20);hello(sock);payload=b'BitSkim host to bridged Win16 fixture\n';name=b'LANBACK.TXT';frame(sock,2,struct.pack('!IIH',0,len(payload),len(name))+name);assert read(sock)==(3,b'');frame(sock,5,payload);frame(sock,6,struct.pack('!I',zlib.crc32(payload)));assert read(sock)==(7,b'')
   saved=(folder/'LANBACK.TXT').read_bytes();assert saved==payload
   record('native-receive-via-LAN',disk_bytes_match=True,bytes=len(saved),sha256=hashlib.sha256(saved).hexdigest())
   end=time.monotonic()+10
   while time.monotonic()<end:
    if (folder/'RESULT.TXT').exists() and 'BRIDGED_DISCOVERY_ACCEPTANCE' in (folder/'RESULT.TXT').read_text():break
    time.sleep(.1)
   native=(folder/'RESULT.TXT').read_text();assert 'FAIL ' not in native and 'PASS BRIDGED_DISCOVERY_ACCEPTANCE' in native,native
   assert sorted(p.name for p in folder.iterdir())==['LANBACK.TXT','LANQA.TXT','RESULT.TXT']
   print(native,flush=True);record('native-acceptance',all_passed=True,unexpected_files=False)
  finally:stop.set();thread.join(timeout=2)
if __name__=='__main__':main()
