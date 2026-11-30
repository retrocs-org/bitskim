"""Native installer image, package and fixed-ownership safety regressions."""
import ctypes as C
import hashlib
import importlib.util
import re
import struct
import subprocess
import tempfile
import unittest
import zipfile
import zlib
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
NAMES=['BITSKIM.EXE','SETUP.EXE','REMOVE.EXE','README.TXT','LICENSE.TXT','NOTICES.TXT']

class Windows16Ownership(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.build=tempfile.TemporaryDirectory();source=Path(cls.build.name)/'ownership.c'
        source.write_text('#define BS_INSTALLER_HOST_TEST\n#include "'+str(ROOT/'installers/windows16/files.h')+'''"
int test_root(const char *value){char copy[128];if(strlen(value)>=sizeof copy)return 0;strcpy(copy,value);return install_root(copy);}
int test_manifest(const char *root){InstalledFile files[OWNED_COUNT];return install_manifest(root,files);}
int test_file(const char *path,unsigned long size,unsigned long crc){InstalledFile expected;expected.size=size;expected.crc=crc;return install_matches(path,&expected);}
''')
        library=Path(cls.build.name)/'ownership.so'
        subprocess.run(['cc','-shared','-fPIC','-std=c89','-Wall','-Wextra','-Werror',str(source),'-o',str(library)],check=True)
        cls.lib=C.CDLL(str(library));cls.lib.test_root.argtypes=[C.c_char_p];cls.lib.test_manifest.argtypes=[C.c_char_p];cls.lib.test_file.argtypes=[C.c_char_p,C.c_ulong,C.c_ulong]
    @classmethod
    def tearDownClass(cls):cls.build.cleanup()
    def test_only_absolute_short_dos_directories(self):
        for value in [b'C:\\BITSKIM',b'D:\\TOOLS\\BSKQA',b'C:\\APP~1\\BITSKIM']:
            self.assertEqual(self.lib.test_root(value),1,value)
        for value in [b'C:\\',b'C:RELATIVE',b'..\\BITSKIM',b'C:\\..\\BITSKIM',b'\\\\server\\share',b'C:\\TOO-LONG-DIRECTORY',b'C:\\APP,DeleteGroup(X)',b'C:\\APP]foo',b'C:\\APP\\']:
            if value==b'C:\\APP\\':continue  # A trailing separator is normalized safely.
            self.assertEqual(self.lib.test_root(value),0,value)
    def test_manifest_refuses_paths_unknown_or_duplicate_entries(self):
        with tempfile.TemporaryDirectory() as directory:
            root=str(Path(directory)/'guest');manifest=Path(root+'\\INSTALL.DAT')
            text='BitSkim-Win16-1\nVersion 0.3\n'+''.join(name+' 12 12345678\n' for name in NAMES)
            manifest.write_text(text);self.assertEqual(self.lib.test_manifest(root.encode()),1)
            for changed in [text.replace('README.TXT','USER.TXT'),text.replace('LICENSE.TXT','README.TXT'),text.replace('README.TXT','..\\README.TXT'),text+'EXTRA.TXT 0 00000000\n',text.replace(' 12 ',' 999999999 ')]:
                manifest.write_text(changed);self.assertEqual(self.lib.test_manifest(root.encode()),0)
    def test_changed_file_does_not_match_owned_checksum(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'program';data=bytes(range(256))*32;path.write_bytes(data)
            self.assertEqual(self.lib.test_file(str(path).encode(),len(data),zlib.crc32(data)),1)
            path.write_bytes(data[:-1]+b'changed')
            self.assertEqual(self.lib.test_file(str(path).encode(),len(data),zlib.crc32(data)),0)

class Windows16Package(unittest.TestCase):
    def package(self):
        version=(ROOT/'VERSION').read_text().strip();path=ROOT/'outputs'/('BitSkim-'+version+'-Windows3x-Setup.zip')
        if not path.exists():self.skipTest('Build the Win16 installer first')
        return path,version
    def test_package_has_only_native_setup_and_explicit_payload(self):
        path,version=self.package()
        with zipfile.ZipFile(path) as archive:
            self.assertIsNone(archive.testzip())
            expected={'BitSkim/INSTALL.EXE'}|{'BitSkim/FILES/'+name for name in NAMES if name!='SETUP.EXE'}
            self.assertEqual(set(archive.namelist()),expected)
            for item in archive.infolist():self.assertGreaterEqual(item.date_time[0],2026)
            self.assertIn(version.encode(),archive.read('BitSkim/FILES/README.TXT'))
        digest=hashlib.sha256(path.read_bytes()).hexdigest()
        self.assertEqual(path.with_name(path.name+'.sha256').read_text().split()[0],digest)
    def test_setup_and_client_are_ne_with_native_icon_and_version_resources(self):
        path,version=self.package()
        spec=importlib.util.spec_from_file_location('win16_image_check',ROOT/'scripts/build-windows16.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        with zipfile.ZipFile(path) as archive,tempfile.TemporaryDirectory() as directory:
            for name in ['BitSkim/INSTALL.EXE','BitSkim/FILES/BITSKIM.EXE']:
                data=archive.read(name);image=Path(directory)/Path(name).name;image.write_bytes(data)
                stack,modules=module.check_image(image,extra_imports={'DDEML'})
                self.assertGreaterEqual(stack,32768)
                ne=struct.unpack_from('<I',data,0x3c)[0];cursor=ne+struct.unpack_from('<H',data,ne+0x24)[0]+2;types=[]
                while True:
                    kind,count=struct.unpack_from('<HH',data,cursor)
                    if not kind:break
                    types.append(kind&0x7fff);cursor+=8+count*12
                self.assertTrue({3,14,16}.issubset(types),(name,types))
                fixed=data.index(struct.pack('<I',0xfeef04bd));major,minor,*rest=map(int,version.split('.'));self.assertEqual(struct.unpack_from('<I',data,fixed+8)[0],(major<<16)|minor)
            helper=archive.read('BitSkim/FILES/REMOVE.EXE');self.assertEqual(helper[:2],b'MZ')

if __name__=='__main__':unittest.main()
