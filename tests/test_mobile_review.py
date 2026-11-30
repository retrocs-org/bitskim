"""Synthetic device kit must detect damaged copies and never replace a kit."""
from pathlib import Path
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
class MobileReview(unittest.TestCase):
    def test_generated_manifest_detects_modified_missing_extra_files_and_links(self):
        script=ROOT/'scripts/prepare-mobile-review.py'
        with tempfile.TemporaryDirectory() as temporary:
            kit=Path(temporary)/'kit'
            def run(*args):return subprocess.run([sys.executable,str(script),str(kit),*map(str,args)],capture_output=True,text=True)
            self.assertEqual(run('--large-mib','1').returncode,0)
            record=json.loads((kit/'manifest.json').read_text())
            self.assertIn('Nested/Empty/',record['files'])
            self.assertEqual(record['files']['zero.txt']['bytes'],0)
            self.assertEqual(json.loads((kit/'results-template.json').read_text())['status'],'not_run')
            self.assertNotEqual(run('--large-mib','1').returncode,0)
            received=Path(temporary)/'received';shutil.copytree(kit/'Payload',received)
            self.assertEqual(run('--verify',received).returncode,0)
            original=(received/'Native-file.txt').read_bytes()
            (received/'Native-file.txt').write_bytes(b'X'*len(original))
            self.assertNotEqual(run('--verify',received).returncode,0)
            (received/'Native-file.txt').write_bytes(original)
            (received/'extra.txt').write_text('unexpected')
            self.assertNotEqual(run('--verify',received).returncode,0)
            (received/'extra.txt').unlink();(received/'zero.txt').unlink()
            self.assertNotEqual(run('--verify',received).returncode,0)
            (received/'zero.txt').symlink_to(kit/'Payload/zero.txt')
            self.assertNotEqual(run('--verify',received).returncode,0)
