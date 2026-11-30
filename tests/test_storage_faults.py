"""Deterministic fault matrix for the actual approved-receive engine."""
import os
from pathlib import Path
import subprocess
import unittest

ROOT=Path(__file__).resolve().parents[1]
class StorageFaults(unittest.TestCase):
    def test_approved_receives_preserve_originals_under_storage_failures(self):
        prefix=Path(os.environ.get('BITSKIM_OPENSSL_PREFIX',str(ROOT/'work/openssl-macos')))
        if not (prefix/'include/openssl/ssl.h').is_file():self.skipTest('Production OpenSSL development prefix required')
        binary=ROOT/'build/storage-faults';binary.parent.mkdir(exist_ok=True)
        subprocess.run(['cc','-std=c89','-O1','-g','-DBS_OPENSSL','-DBS_STORAGE_STANDALONE','-I'+str(prefix/'include'),'tests/fuzz_storage.c','core/platform.c',str(prefix/'lib/libssl.a'),str(prefix/'lib/libcrypto.a'),'-o',str(binary)],cwd=ROOT,check=True)
        result=subprocess.run([str(binary)],capture_output=True,text=True,timeout=30)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertIn('16 modes',result.stdout)
