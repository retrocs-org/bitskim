"""Win16 image and isolated guest regressions found during native review."""
import importlib.util
import struct
import subprocess
from unittest.mock import patch
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from win311_environment import claim, prepare
spec = importlib.util.spec_from_file_location('win16_build', ROOT / 'scripts/build-windows16.py')
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)

class Windows16(unittest.TestCase):
    def image(self):
        image = ROOT / 'build/windows16/BITSKIM.EXE'
        if not image.is_file():
            self.skipTest('Build the native Win16 image first')
        return image

    def test_actual_ne_image_has_required_stack(self):
        stack, modules = build.check_image(self.image())
        self.assertGreaterEqual(stack, 32768)
        self.assertIn('WINSOCK', modules)

    def test_reject_linker_preset_stack_regression(self):
        data = bytearray(self.image().read_bytes())
        offset = struct.unpack_from('<I', data, 0x3c)[0]
        struct.pack_into('<H', data, offset + 0x12, 8192)
        with tempfile.TemporaryDirectory() as directory:
            image = Path(directory) / 'regression.exe'
            image.write_bytes(data)
            with self.assertRaisesRegex(ValueError, 'stack too small'):
                build.check_image(image)

    def test_guest_preserves_original_and_excludes_saved_passwords(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            source, target = base / 'old', base / 'new'
            for name in ['WIN.COM', 'WINSOCK.DLL', 'SYSTEM/VTCP.386', 'SYSTEM/NE2000.386', 'IFSHLP.SYS', 'SAVED.PWL']:
                file = source / 'WINDOWS' / name
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_bytes(b'local fixture')
            prepare(target, source, ROOT)
            self.assertTrue((source / 'WINDOWS/SAVED.PWL').is_file())
            self.assertFalse((target / 'drive/WINDOWS/SAVED.PWL').exists())
            config = target / 'config/win311.conf'
            self.assertNotIn('tcp_port_forwards', config.read_text())
            self.assertNotIn('mount C /', config.read_text())
            config.write_text('custom guest settings\n')
            prepare(target, source, ROOT)
            self.assertEqual(config.read_text(), 'custom guest settings\n')

    def test_single_guest_lock_prevents_parallel_staging(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with claim(root):
                with self.assertRaisesRegex(SystemExit, 'already running'):
                    claim(root)
            with claim(root):
                pass

    def test_bridge_and_nat_forwarding_cannot_be_combined(self):
        result=subprocess.run([sys.executable,str(ROOT/'scripts/run-windows16.py'),'--bridge','en0','--receive-test','--stage-only'],capture_output=True,text=True)
        self.assertEqual(result.returncode,2)
        self.assertIn('not allowed with argument',result.stderr)

    def test_bridge_refuses_unknown_or_enabled_windows_sharing(self):
        from win311_bridge import launch_bridge
        with tempfile.TemporaryDirectory() as directory:
            home=Path(directory)
            for name in ['amiga/vmnet-helper-0.13.0/bin/vmnet-helper','msdos/bin/dosbox-x-vmnet']:
                path=home/'Development/tools'/name;path.parent.mkdir(parents=True,exist_ok=True);path.touch()
            root=home/'guest';settings=root/'drive/WINDOWS/SYSTEM.INI';settings.parent.mkdir(parents=True)
            for text in ['','FileSharing=No\nPrintSharing=No\nEnableSharing=Yes\n','FileSharing=No\nPrintSharing=No\nEnableSharing=No\nEnableSharing=Yes\n']:
                settings.write_text(text)
                with self.subTest(settings=text),patch('win311_bridge.Path.home',return_value=home),patch('win311_bridge.subprocess.Popen') as process:
                    with self.assertRaisesRegex(RuntimeError,'sharing is disabled'):launch_bridge(root,'en0',None)
                    process.assert_not_called()

if __name__ == '__main__':
    unittest.main()
