"""Keep the development version consistent without relabelling old release evidence."""
import importlib.util
import plistlib
from pathlib import Path
import re
import sys
import unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import build_provenance
spec=importlib.util.spec_from_file_location('version_release_tool',ROOT/'scripts/release.py')
release=importlib.util.module_from_spec(spec);spec.loader.exec_module(release)

class VersionMetadata(unittest.TestCase):
 def test_native_resource_versions_match_version_file(self):
  version=(ROOT/'VERSION').read_text().strip();numbers=tuple(map(int,version.split('.')));resource=numbers+(0,)*(4-len(numbers))
  self.assertEqual(re.search(r'#define BS_VERSION "([^"]+)"',(ROOT/'core/bitskim.h').read_text())[1],version)
  info=plistlib.loads((ROOT/'clients/macos/Info.plist').read_bytes())
  self.assertEqual(info['CFBundleShortVersionString'],version);self.assertEqual(info['CFBundleVersion'],version)
  ios=(ROOT/'clients/ios/project.yml').read_text()
  self.assertEqual(re.search(r"MARKETING_VERSION: '([^']+)'",ios)[1],version)
  self.assertEqual(int(re.search(r"CURRENT_PROJECT_VERSION: '(\d+)'",ios)[1]),numbers[1])
  android=(ROOT/'clients/android/app/build.gradle').read_text()
  self.assertIn("versionName new File(root, 'VERSION').text.trim()",android)
  self.assertEqual(int(re.search(r'versionCode (\d+)',android)[1]),numbers[1])
  for name in ('windows','windows-legacy'):
   text=(ROOT/'clients'/name/'BitSkim.rc').read_text()
   for field in ('FILEVERSION','PRODUCTVERSION'):
    self.assertEqual(tuple(map(int,re.search(field+r' ([0-9,]+)',text)[1].split(','))),resource)
   self.assertIn('"FileVersion", "'+version+'\\0"',text)
  manifest=(ROOT/'clients/windows/BitSkim.manifest').read_text()
  self.assertIn('version="'+'.'.join(map(str,resource))+'"',manifest)
  for name in ('BitSkim.nsi','BitSkim-Classic.nsi'):
   self.assertIn('VIProductVersion "'+'.'.join(map(str,resource))+'"',(ROOT/'installers/windows'/name).read_text())
 def test_release_assets_and_build_guards_target_current_version(self):
  version=(ROOT/'VERSION').read_text().strip()
  for name in release.REPOSITORY_PACKAGES:self.assertTrue(name.startswith('BitSkim-'+version),name)
  for paths in build_provenance.ARTIFACTS.values():
   for name in paths:
    if name.startswith('outputs/'):self.assertTrue(Path(name).name.startswith('BitSkim-'+version),name)
  for script in (ROOT/'scripts').glob('build-*.sh'):
   for match in re.finditer(r'\[ "\$\(cat VERSION\)" = "?([0-9.]+)"? \]',script.read_text()):
    self.assertEqual(match[1],version,str(script))
 def test_installer_still_protects_both_published_versions(self):
  text=(ROOT/'installers/windows/BitSkim.nsi').read_text()
  for version in ('0.1','0.2',(ROOT/'VERSION').read_text().strip()):self.assertIn('Local\\BitSkim'+version,text)
  review=(ROOT/'scripts/prepare-windows-installer-review.py').read_text()
  self.assertIn('-DEARLIER_APP_MUTEX=Local\\\\BitSkimInstallerTest-0.2',review)

 def test_pairing_identifier_remains_compatible_with_first_release(self):
  source=(ROOT/'core/tls.h').read_text()
  self.assertEqual(re.findall(r'identity\[\]="([^"]+)"',source),['BitSkim-0.1','BitSkim-0.1'])
