"""Validate Aminet metadata and exercise uploads only with a simulated FTP client."""
import hashlib,importlib.util,json,sys,tempfile,unittest,subprocess
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'scripts'))
import aminet_release as a
class AminetRelease(unittest.TestCase):
 def setUp(self):
  mocked=patch.object(a,'validate_archive');self.archive_check=mocked.start();self.addCleanup(mocked.stop)
 def test_readme_format_required_fields_and_version(self):
  text=a.readme('sender@example.org (Uploader)')
  self.assertTrue(text.startswith('Short:'));self.assertNotIn('\r',text)
  self.assertTrue(all(len(line)<=78 for line in text.splitlines()))
  fields=dict(line.split(':',1) for line in text.split('\n\n')[0].splitlines())
  for name in ('Short','Uploader','Type','Architecture'):self.assertIn(name,fields)
  self.assertLessEqual(len(fields['Short'].strip()),40)
  self.assertEqual(fields['Version'].strip(),'0.3');self.assertEqual(fields['Type'].strip(),'comm/tcp')
  self.assertIn('Distribution:',text);self.assertIn('VERSION CHANGELOG',text);self.assertNotIn('initial public release',text)
  self.assertRegex(text,r'(?m)^0\.3(?: - .*)?$');self.assertIn('0.1 - Initial release',text)
  self.assertLess(text.index('\n0.3'),text.index('\n0.1 - Initial release'))
  flattened=' '.join(text.split())
  self.assertIn('Written-file CRC32 readback verification for incoming files from legacy peers',flattened)
  self.assertIn('Direct file sharing between native macOS, Windows and AmigaOS clients',flattened)
  self.assertIn('Platform installers and portable packages, plus coordinated build, signing, packaging and release-publication scripts.',flattened)
 def test_short_description_generation_accepts_40_and_rejects_41(self):
  with patch.object(a,'SHORT_DESCRIPTION','s'*40):
   text=a.readme('sender@example.org')
   self.assertEqual(len(text.splitlines()[0].split(':',1)[1].strip()),40)
  with patch.object(a,'SHORT_DESCRIPTION','s'*41):
   with self.assertRaisesRegex(ValueError,'Short:.*40'):a.readme('sender@example.org')
 def test_short_description_must_be_present_nonempty_and_unique(self):
  for text in ('Author: Example\n\nBody\n','Short:   \n\nBody\n','Short: First\nShort: Second\n\nBody\n'):
   with self.subTest(text=text),self.assertRaisesRegex(ValueError,'Short:'):a.validate_short_description(text)
 def test_overlong_short_is_rejected_before_ftp_even_for_retained_releases(self):
  for published in (False,True):
   with self.subTest(published=published),tempfile.TemporaryDirectory() as d,patch.object(a,'verify',return_value={'source_sha256':'source'}):
    folder=Path(d);self.bundle(folder);path=folder/a.README
    text=path.read_text();text='Short:        '+'s'*41+'\n'+text.split('\n',1)[1];path.write_text(text,encoding='ascii')
    manifest=json.loads((folder/'submission.json').read_text());manifest['files'][a.README]=a.digest(path);(folder/'submission.json').write_text(json.dumps(manifest))
    with patch.object(a.ftplib,'FTP') as ftp:
     with self.assertRaisesRegex(ValueError,'Short:.*40'):a.upload(folder,True,ftp_factory=ftp,published=published)
     ftp.assert_not_called()
    self.assertFalse((folder/'upload-receipt.json').exists())
 def test_submission_accepts_exactly_40_character_short(self):
  with tempfile.TemporaryDirectory() as d,patch.object(a,'verify',return_value={'source_sha256':'source'}):
   folder=Path(d)
   with patch.object(a,'SHORT_DESCRIPTION','s'*40):self.bundle(folder)
   self.assertEqual(a.check(folder)['version'],'0.3')
 def test_missing_contact_and_header_injection_are_rejected(self):
  for value in (None,'','not-an-email','a@example.org\nType: bad','a@example.org\x00'):
   with self.assertRaises(ValueError):a.readme(value)
  with self.assertRaises(ValueError):a.readme('a@example.org','Author\nOther: injected')
 def bundle(self,folder):
  (folder/a.ARCHIVE).write_bytes(b'archive fixture')
  (folder/a.README).write_text(a.readme('sender@example.org'),encoding='ascii')
  manifest={'version':'0.3','host':a.HOST,'directory':'/new','uploader':'sender@example.org','category':a.CATEGORY,'source_sha256':'source','files':{name:a.digest(folder/name) for name in (a.ARCHIVE,a.README)}}
  (folder/'submission.json').write_text(json.dumps(manifest))
 def test_confirmation_required_before_any_connection(self):
  def forbidden():self.fail('Unexpected FTP connection')
  with tempfile.TemporaryDirectory() as d:
   with self.assertRaisesRegex(ValueError,'confirm-upload'):a.upload(Path(d),ftp_factory=forbidden)
 def test_upload_only_sends_pair_in_order_and_records_pending_review(self):
  with tempfile.TemporaryDirectory() as d,patch.object(a,'verify',return_value={'source_sha256':'source'}):
   folder=Path(d);self.bundle(folder);calls=[]
   class FTP:
    def __enter__(self):return self
    def __exit__(self,*args):pass
    def connect(self,*args,**kwargs):calls.append(('connect',args))
    def login(self,*args):calls.append(('login',args))
    def cwd(self,path):calls.append(('cwd',path))
    def nlst(self,*args):return []
    def storbinary(self,command,stream):calls.append((command,stream.read()))
   a.upload(folder,True,ftp_factory=FTP)
   self.assertEqual([c[0] for c in calls if c[0].startswith('STOR ')],['STOR bitskim.lha','STOR bitskim.readme'])
   self.assertEqual(calls[0][1],(a.HOST,21));self.assertEqual(calls[1][1],('anonymous','sender@example.org'))
   self.assertEqual(json.loads((folder/'upload-receipt.json').read_text())['status'],'transferred-awaiting-aminet-review')
   with self.assertRaisesRegex(ValueError,'receipt'):a.upload(folder,True,ftp_factory=FTP)
 def test_tampering_and_changed_source_fail_before_upload(self):
  with tempfile.TemporaryDirectory() as d,patch.object(a,'verify',return_value={'source_sha256':'source'}):
   folder=Path(d);self.bundle(folder);(folder/a.ARCHIVE).write_bytes(b'changed')
   with self.assertRaisesRegex(ValueError,'changed'):a.check(folder)
   self.bundle(folder)
   with patch.object(a,'verify',return_value={'source_sha256':'different'}):
    with self.assertRaisesRegex(ValueError,'different source'):a.check(folder)
 def test_partial_transfer_is_recorded_without_automatic_retry(self):
  with tempfile.TemporaryDirectory() as d,patch.object(a,'verify',return_value={'source_sha256':'source'}):
   folder=Path(d);self.bundle(folder)
   class FTP:
    def __enter__(self):return self
    def __exit__(self,*args):pass
    def connect(self,*args,**kwargs):pass
    def login(self,*args):pass
    def cwd(self,*args):pass
    def nlst(self,*args):return []
    def storbinary(self,command,stream):
     if command.endswith('.readme'):raise OSError('simulated disconnect')
   with self.assertRaisesRegex(RuntimeError,'partial'):a.upload(folder,True,ftp_factory=FTP)
   receipt=json.loads((folder/'upload-receipt.json').read_text())
   self.assertEqual(receipt['completed'],['bitskim.lha']);self.assertEqual(receipt['status'],'failed-may-be-partial')
 def test_prepare_checks_extracted_payload_and_builds_matching_pair(self):
  import amiga_release
  try:tool=amiga_release.writer()
  except RuntimeError:self.skipTest('No LHA writer available for extraction integration test')
  with tempfile.TemporaryDirectory() as d,patch.object(a,'verify',return_value={'source_sha256':'source'}):
   root=Path(d);(root/'CHANGELOG.MD').write_text((ROOT/'CHANGELOG.MD').read_text());out=root/'outputs';out.mkdir();stage=root/'stage';(stage/'BitSkim').mkdir(parents=True)
   file=stage/'BitSkim/demo';file.write_bytes(b'fixture payload')
   archive=out/'BitSkim-0.3.lha'
   subprocess.run([tool,'ao5g0q2',str(archive),'BitSkim/demo'],cwd=stage,check=True)
   amiga_release.normalize_lha_paths(archive,{'BitSkim/demo'})
   (out/'BitSkim-0.3.lha.sha256').write_text(a.digest(archive)+'  '+archive.name+'\n')
   with patch.object(amiga_release,'payload',return_value={'BitSkim/demo':file}):
    folder=a.prepare('sender@example.org',root=root)
    self.assertEqual((folder/a.ARCHIVE).read_bytes(),archive.read_bytes())
    self.assertEqual(a.check(folder,root)['source_sha256'],'source')
    self.assertFalse((folder/'upload-receipt.json').exists())
    file.write_bytes(b'newer build payload')
    with self.assertRaisesRegex(ValueError,'does not match'):a.prepare('sender@example.org',root=root)
 def test_template_is_distinct_from_submittable_readme(self):
  with tempfile.TemporaryDirectory() as d:
   path=a.template(Path(d));self.assertEqual(path.suffix,'.template');self.assertIn('<YOUR REAL EMAIL REQUIRED>',path.read_text())
