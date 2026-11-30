"""Official Aminet packaging/update rules; every FTP interaction here is fake."""
from datetime import datetime, timezone
import contextlib
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import test_aminet_release as fixtures
import test_release_tool as release_fixtures
import aminet_release as a
import aminet_rules as rules


class PublishedFTP:
    def __init__(self, names=(), version='0.1', stamp='20261127000000'):
        self.names, self.version, self.stamp = list(names), version, stamp
        self.commands, self.writes = [], []
    def __enter__(self): return self
    def __exit__(self, *args): pass
    def connect(self, *args, **kwargs): self.commands.append('connect')
    def login(self, *args): self.commands.append('login')
    def cwd(self, path): self.commands.append('CWD ' + path)
    def nlst(self, path=None):
        self.commands.append('NLST ' + (path or '/new'))
        return self.names if path else []
    def retrbinary(self, command, consume):
        self.commands.append(command)
        consume(('Short: Previous package\nVersion: ' + self.version + '\n\nPrevious changes.\n').encode())
    def sendcmd(self, command):
        self.commands.append(command)
        return '213 ' + self.stamp
    def storbinary(self, command, stream): self.writes.append(command)


class AminetRules(unittest.TestCase):
    def values(self, replaces=()):
        return rules.validate_readme(a.readme('sender@example.org', replaces=replaces),
                                     'sender@example.org', '0.3', a.CATEGORY)
    def published(self, ftp, values=None):
        return rules.published_check(ftp, values or self.values(), a.CATEGORY, a.ARCHIVE,
                                     a.README, now=datetime(2026, 11, 28, tzinfo=timezone.utc))
    def test_filename_pair_characters_length_case_and_version(self):
        rules.validate_names('bitskim.lha', 'bitskim.readme')
        for pair in [('bitskim.lha','BitSkim.readme'),('bitskim.zip','bitskim.readme'),
                     ('../bitskim.lha','bitskim.readme'),('bit skim.lha','bit skim.readme'),
                     ('bitskim-0.3.lha','bitskim-0.3.readme'),('s'*24+'.lha','s'*24+'.readme')]:
            with self.subTest(pair=pair), self.assertRaises(ValueError): rules.validate_names(*pair)
    def test_required_headers_and_submission_identity(self):
        text=a.readme('sender@example.org')
        for key in ('Short','Uploader','Type','Architecture','Version'):
            changed='\n'.join(line for line in text.split('\n') if not line.startswith(key+':'))
            with self.subTest(key=key),self.assertRaises(ValueError):
                rules.validate_readme(changed,'sender@example.org','0.3',a.CATEGORY)
        for old,new in [('comm/tcp','util/misc'),('m68k-amigaos >= 3.0.0','generic'),
                        ('Distribution: Aminet','Distribution: Everywhere'),
                        ('Version:      0.3','Version:      0.1')]:
            with self.subTest(new=new),self.assertRaises(ValueError):
                rules.validate_readme(text.replace(old,new,1),'sender@example.org','0.3',a.CATEGORY)
    def test_readme_structure_encoding_and_short_purpose(self):
        text=a.readme('sender@example.org')
        changed=[text.replace('\n','\r\n'),text.rstrip('\n'),text+'x'*77+'\n',
                 text.replace('Author:', 'Short:',1),text.replace('Author:', 'Wrapped header',1),
                 text.replace('BitSkim shares','BitSkim\x00 shares'),text+'Möte\n',
                 text.replace('Local network file sharing','BitSkim 0.3 for AmigaOS'),
                 text.replace('Local network file sharing','File sharing for Amiga'),
                 text.replace('Local network file sharing','File sharing v2'),
                 text.replace('Local network file sharing','File sharing on Windows'),
                 text.replace('Author:','Kurz:         '+('k'*41)+'\nAuthor:',1)]
        for candidate in changed:
            with self.subTest(candidate=candidate[:100]),self.assertRaises(ValueError):
                rules.validate_readme(candidate,'sender@example.org','0.3',a.CATEGORY)
    def test_replaces_only_explicit_existing_project_paths(self):
        old='comm/tcp/BitSkim-0.1.lha';self.assertEqual(self.values([old])['Replaces'],old)
        for value in [['comm/tcp/*'],['comm/tcp/unrelated.lha'],['util/misc/bitskim.lha'],
                      [old,old],['comm/tcp/../bitskim.lha'],['comm/tcp/bitskim-'+('x'*30)+'.lha']]:
            with self.subTest(value=value),self.assertRaises(ValueError):self.values(value)
        with self.assertRaisesRegex(ValueError,'not present'):
            self.published(PublishedFTP(),self.values([old]))
    def test_first_upload_does_not_request_removal_or_version_reads(self):
        ftp=PublishedFTP(['other.lha','bitskim-tools.lha']);self.assertEqual(self.published(ftp),[])
        self.assertEqual(ftp.commands,['NLST /comm/tcp'])
    def test_same_version_stops_before_upload_and_receipt(self):
        for published in (False,True):
            with tempfile.TemporaryDirectory() as temp,patch.object(a,'verify',return_value={'source_sha256':'source'}),patch.object(a,'validate_archive'):
                folder=Path(temp);fixtures.AminetRelease().bundle(folder);ftp=PublishedFTP(['bitskim.lha','bitskim.readme'],version='0.3')
                with self.assertRaisesRegex(ValueError,'already has version'):
                    a.upload(folder,True,ftp_factory=lambda:ftp,published=published)
                self.assertEqual(ftp.writes,[]);self.assertFalse((folder/'upload-receipt.json').exists())
    def test_different_version_allowed_with_weekly_advice_and_history(self):
        ftp=PublishedFTP(['/comm/tcp/bitskim.lha','bitskim.readme']);output=io.StringIO()
        with contextlib.redirect_stdout(output):prior=self.published(ftp)
        self.assertEqual(prior[0]['version'],'0.1');self.assertIn('archive_modified_at',prior[0])
        self.assertIn('weekly',output.getvalue());self.assertEqual(ftp.writes,[])
    def test_old_filename_needs_explicit_replaces_and_different_version(self):
        old='comm/tcp/BitSkim-0.1.lha';ftp=PublishedFTP(['BitSkim-0.1.lha','BitSkim-0.1.readme'],stamp='20261101000000')
        with self.assertRaisesRegex(ValueError,'Replaces'):self.published(ftp)
        self.assertEqual(self.published(ftp,self.values([old]))[0]['archive'],'BitSkim-0.1.lha')
        ftp.version='0.3'
        with self.assertRaisesRegex(ValueError,'already has version'):self.published(ftp,self.values([old]))
    def test_unreadable_directory_or_previous_readme_blocks_update(self):
        ftp=PublishedFTP(['bitskim.lha'])
        with patch.object(ftp,'nlst',side_effect=OSError('unavailable')):
            with self.assertRaisesRegex(RuntimeError,'inspect'):self.published(ftp)
        with patch.object(ftp,'retrbinary',side_effect=OSError('unavailable')):
            with self.assertRaisesRegex(RuntimeError,'previous'):self.published(ftp)
        with patch.object(ftp,'retrbinary',side_effect=lambda command,consume:consume(b'Short: old\n\nNo version.\n')):
            with self.assertRaisesRegex(ValueError,'no readable Version'):self.published(ftp)
        self.assertEqual(ftp.writes,[])
    def test_missing_timestamp_is_advisory_not_a_fake_absolute_week_limit(self):
        ftp=PublishedFTP(['bitskim.lha'],stamp='unsupported');output=io.StringIO()
        with contextlib.redirect_stdout(output):self.published(ftp)
        self.assertIn('manually',output.getvalue())
    def test_archive_check_requires_real_lha_and_unix_reader_success(self):
        with tempfile.TemporaryDirectory() as temp:
            archive=Path(temp)/'bitskim.lha';archive.write_bytes(b'not an archive')
            with self.assertRaisesRegex(ValueError,'real LHA'):a.validate_archive(archive)
            archive.write_bytes(b'\x16\x00-lh5-'+b'\x00'*20)
            with patch('amiga_release.writer',return_value='/trusted/lha'),patch.object(a.subprocess,'run',return_value=subprocess.CompletedProcess([],2)):
                with self.assertRaisesRegex(ValueError,'integrity'):a.validate_archive(archive)
    def test_coordinated_preparation_passes_replacements_to_aminet(self):
        release=release_fixtures.release
        with tempfile.TemporaryDirectory() as temp:
            root,fixture=release_fixtures.ReleaseTool().setup_release(temp)
            notes=root/'notes.md';notes.write_text('Reviewed notes')
            inventory={name:release.digest(root/'outputs'/name) for name in fixture['files']}
            config=dict(release.DEFAULTS,aminet=True,uploader='sender@example.org',
                        gitlab='https://gitlab.example.invalid/team/app',
                        aminet_replaces=['comm/tcp/BitSkim-0.1.lha'])
            with patch.object(release,'check_builds'),patch.object(release,'check_source_archive'),\
                 patch.object(release,'validate_notes',side_effect=lambda text,root:text),\
                 patch.object(release,'inventory',return_value=inventory),\
                 patch.object(release,'clean_commit',return_value='a'*40),patch.object(a,'prepare') as prepare:
                release.prepare(config,notes,root)
                prepare.assert_called_once_with('sender@example.org','BitSkim contributors',root,
                                                replaces=['comm/tcp/BitSkim-0.1.lha'])
    def test_real_unix_lha_detects_corrupt_payload(self):
        import amiga_release
        try:tool=amiga_release.writer()
        except RuntimeError:self.skipTest('Unix LHa required for archive integration check')
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp);(folder/'fixture').write_bytes(bytes(range(256))*10);archive=folder/'bitskim.lha'
            subprocess.run([tool,'ao5g0q2',str(archive),'fixture'],cwd=folder,check=True,capture_output=True)
            a.validate_archive(archive)
            data=bytearray(archive.read_bytes());data[-2]^=255;archive.write_bytes(data)
            with self.assertRaisesRegex(ValueError,'integrity'):a.validate_archive(archive)
