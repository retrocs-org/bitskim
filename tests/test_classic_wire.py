"""Exercise the actual classic prototype's bounded wire parser on the host."""
import ctypes as C,struct,subprocess,tempfile,unittest,zlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class ClassicWire(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.temp=tempfile.TemporaryDirectory();p=Path(cls.temp.name);source=p/'wire.c'
  source.write_text('#include "'+str(ROOT/'clients/mac-classic/wire.h')+'"\nint header(const unsigned char*p){int kind;unsigned long size;return classic_header(p,&kind,&size);}\nint offer(const unsigned char*p,unsigned long n){char name[32];unsigned long size;return classic_offer(p,n,name,&size);}\nunsigned long crc(const unsigned char*p,unsigned long n){return classic_crc(0,p,n);}\nint roundtrip(unsigned long n){unsigned char p[4];classic_put32(p,n);return classic_get32(p)==n;}\n')
  library=p/'wire.so';subprocess.run(['cc','-shared','-fPIC','-std=c89','-Wall','-Wextra','-Werror',str(source),'-o',str(library)],check=True)
  cls.lib=C.CDLL(str(library));cls.lib.header.argtypes=[C.c_char_p];cls.lib.offer.argtypes=[C.c_char_p,C.c_ulong];cls.lib.crc.argtypes=[C.c_char_p,C.c_ulong];cls.lib.crc.restype=C.c_ulong;cls.lib.roundtrip.argtypes=[C.c_ulong]
 @classmethod
 def tearDownClass(cls):cls.temp.cleanup()
 def test_bad_headers_and_unbounded_frames_are_refused(self):
  good=struct.pack('!4sHHI',b'BSK1',2,0,12);self.assertEqual(self.lib.header(good),1)
  for magic,kind,flags,size in [(b'BSK2',2,0,12),(b'BSK1',65535,0,12),(b'BSK1',2,1,12),(b'BSK1',5,0,4097)]:self.assertEqual(self.lib.header(struct.pack('!4sHHI',magic,kind,flags,size)),0)
 def test_hfs_unsafe_names_and_unrepresentable_sizes_are_refused(self):
  for name in [b'..',b':System',b'../file',b'a\\b',b'x'*32,b'caf\xc3\xa9',b'embedded\0name']:
   payload=struct.pack('!IIH',0,1,len(name))+name;self.assertEqual(self.lib.offer(payload,len(payload)),0,name)
  for size in [0,2147483647]:
   payload=struct.pack('!IIH',0,size,8)+b'file.bin';self.assertEqual(self.lib.offer(payload,len(payload)),1)
  payload=struct.pack('!IIH',0,2147483648,8)+b'file.bin';self.assertEqual(self.lib.offer(payload,len(payload)),0)
 def test_crc_and_network_byte_order(self):
  for data in [b'',b'123456789',bytes(range(256))*100]:self.assertEqual(self.lib.crc(data,len(data)),zlib.crc32(data))
  for n in [0,1,0x12345678,0xffffffff]:self.assertEqual(self.lib.roundtrip(n),1)
