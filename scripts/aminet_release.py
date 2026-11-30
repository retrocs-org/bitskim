#!/usr/bin/env python3
"""Prepare a reviewed Aminet submission; uploading is always explicit."""
from pathlib import Path
from release_paths import output_dir
import argparse,email.utils,ftplib,hashlib,json,re,textwrap,os,subprocess
from datetime import datetime,timezone
from aminet_rules import ARCHITECTURE,validate_names,validate_readme,replacements,published_check
from build_provenance import verify
ROOT=Path(__file__).resolve().parents[1]
HOST='main.aminet.net'
CATEGORY='comm/tcp'
ARCHIVE='bitskim.lha'
README='bitskim.readme'
SHORT_DESCRIPTION='Local network file sharing'
SHORT_DESCRIPTION_MAX=40

def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def contact(value):
    if not value or any(ord(c)<32 or ord(c)>126 for c in value):raise ValueError('Supply a plain ASCII uploader email/name without control characters')
    _,address=email.utils.parseaddr(value)
    if not re.fullmatch(r'[^\s@<>]+@[^\s@<>]+\.[^\s@<>]+',address):raise ValueError('A real, readable uploader email is required for Aminet')
    return address

def validate_short_description(text):
    headers=text.split('\n\n',1)[0].splitlines()
    values=[line.partition(':')[2].strip() for line in headers if line.startswith('Short:')]
    if len(values)!=1 or not values[0] or len(values[0])>SHORT_DESCRIPTION_MAX:
        raise ValueError('Aminet Short: must contain one description of 1 to 40 characters (excluding the field name and padding)')

def readme(uploader,author='BitSkim contributors',root=ROOT,version='0.3',tag=None,replaces=()):
    from release_notes import version_changes,plain
    validate_names(ARCHIVE,README)
    contact(uploader)
    if not author or len(author)>64 or any(ord(c)<32 or ord(c)>126 for c in author):raise ValueError('Author must be a short ASCII name')
    headers=[('Short',SHORT_DESCRIPTION),('Author',author),('Uploader',uploader),('Type',CATEGORY),('Version',version),('Architecture',ARCHITECTURE),('Requires','AmigaOS 3.x, 68000+, bsdsocket.library v4'),('Distribution','Aminet'),('URL','https://bitskim.retrocs.org/')]
    replacing=replacements(replaces,CATEGORY)
    if replacing:headers.append(('Replaces','; '.join(replacing)))
    lines=[f'{key+":":14}{value}' for key,value in headers]
    def paragraph(text):lines.extend(['']+textwrap.wrap(plain(text),76,break_long_words=False,break_on_hyphens=False))
    paragraph('BitSkim shares files between classic AmigaOS and modern computers on an IPv4 local network. The Amiga package includes the app, standalone Preferences, AmigaGuide, Workbench icons and Installer script.')
    paragraph('FEATURES')
    paragraph('Automatic discovery, manual IPv4, receive approval, save paths, themed Workbench windows, iconified reception, ARexx and progress/speed. Amiga transfers are plaintext and names are unverified; use a trusted network. Features and validation differ between clients.')
    paragraph('INSTALLATION')
    paragraph('Unpack bitskim.lha and open Install. Main app, Preferences and shared resources have selectable destinations; help and ENV:/ENVARC: settings use standard locations. MultiView opens the guide. The system Installer V42 or later is required and is not redistributed. Keep the unpacked package for updates and uninstall.')
    paragraph('SOURCE AND LICENCE')
    paragraph('BitSkim-owned code is MIT licensed; bundled dependencies retain their own licences. See LICENSE and THIRD-PARTY-NOTICES.MD in the archive.')
    paragraph('Source: https://github.com/retrocs-org/bitskim')
    paragraph('Release: https://github.com/retrocs-org/bitskim/releases/tag/'+(tag or version))
    paragraph('VERSION CHANGELOG')
    current_changes=version_changes(root,version)
    headings=re.findall(r'^## (.+)$',(Path(root)/'CHANGELOG.MD').read_text(),re.M)
    for heading in headings:
        release_version=heading.split()[0]
        paragraph(heading)
        changes=current_changes if release_version==version else version_changes(root,release_version)
        for group,items in changes.items():
            if not items:continue
            paragraph(group.upper())
            for item in items:
                lines.append('')
                lines.extend(textwrap.wrap(plain(item),76,initial_indent='  - ',subsequent_indent='    ',break_long_words=False,break_on_hyphens=False))
    text='\n'.join(lines)+'\n'
    validate_short_description(text)
    validate_readme(text,uploader,version,CATEGORY)
    if any(len(line)>76 for line in lines):raise ValueError('Aminet readme exceeds 76 columns; shorten metadata or changelog URLs')
    return text

def prepare(uploader,author='BitSkim contributors',root=ROOT,replaces=()):
    record=verify('amiga',root)
    archive=output_dir(root) / 'BitSkim-0.3.lha'
    checksum=output_dir(root) / 'BitSkim-0.3.lha.sha256'
    checksum_words=checksum.read_text().split() if checksum.is_file() else []
    if not archive.is_file() or not checksum_words or checksum_words[0]!=digest(archive):
        raise ValueError('Build the verified LHA first with scripts/release-amiga.sh')
    # Compare the release payload against the current build, not just its checksum.
    from amiga_release import payload,writer
    import shutil,subprocess,tempfile
    with tempfile.TemporaryDirectory() as temp:
        reader=shutil.which(os.environ.get('LHA_READER','lha')) or writer()
        subprocess.run([reader,'x',str(archive.resolve())],cwd=temp,check=True,stdout=subprocess.DEVNULL)
        extracted=Path(temp)
        actual={str(p.relative_to(extracted)):digest(p) for p in extracted.rglob('*') if p.is_file()}
        if actual!={name:digest(p) for name,p in payload(root).items()}:raise ValueError('LHA does not match this build; rebuild it before preparing Aminet files')
    text=readme(uploader,author,root,replaces=replaces)
    folder=output_dir(root) / 'aminet';folder.mkdir(parents=True,exist_ok=True)
    if (folder/'upload-receipt.json').exists():raise ValueError('An upload receipt already exists. Review it before preparing another submission; archive that receipt manually first.')
    (folder/ARCHIVE).write_bytes(archive.read_bytes())
    with (folder/README).open('w',encoding='ascii',newline='\n') as stream:stream.write(text)
    manifest={'version':'0.3','host':HOST,'directory':'/new','uploader':uploader,'category':CATEGORY,'source_sha256':record['source_sha256'],
              'files':{name:digest(folder/name) for name in (ARCHIVE,README)}}
    (folder/'submission.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print('Prepared '+str(folder)+'; review bitskim.readme before an explicit upload.')
    return folder

def validate_archive(path):
    from amiga_release import writer
    with path.open('rb') as stream:header=stream.read(22)
    if len(header)<22 or header[2:7] not in (b'-lh0-',b'-lh5-'):
        raise ValueError('Aminet application package must be a real LHA archive')
    tool=writer()  # Explicitly requires the compression-capable Unix LHa implementation.
    result=subprocess.run([tool,'t',str(path.resolve())],capture_output=True)
    if result.returncode:raise ValueError('Aminet LHA failed the Unix LHa integrity test; no upload attempted')

def check(folder,root=ROOT,published=False):
    validate_names(ARCHIVE,README)
    manifest=json.loads((folder/'submission.json').read_text())
    if (manifest['version']!='0.3' and not published) or manifest['host']!=HOST or manifest['directory']!='/new' or manifest['category']!=CATEGORY:raise ValueError('Unexpected Aminet destination or release metadata')
    if set(manifest['files'])!={ARCHIVE,README}:raise ValueError('Unexpected upload file list')
    if not published:
        record=verify('amiga',root)
        if record['source_sha256']!=manifest['source_sha256']:raise ValueError('Submission belongs to a different source build')
    for name,expected in manifest['files'].items():
        if (folder/name).is_symlink() or not (folder/name).is_file():raise ValueError('Aminet submission files must be ordinary files, not links')
        if digest(folder/name)!=expected:raise ValueError('Submission changed after preparation: '+name+'; prepare it again')
    text=(folder/README).read_text(encoding='ascii')
    if '\r' in (folder/README).read_bytes().decode('ascii') or any(len(line)>76 for line in text.splitlines()):raise ValueError('Readme must use LF lines of at most 76 columns')
    validate_short_description(text)
    if not text.startswith('Short:') or f'Uploader:     {manifest["uploader"]}' not in text:raise ValueError('Readme uploader metadata does not match submission')
    contact(manifest['uploader'])
    validate_readme(text,manifest['uploader'],manifest['version'],CATEGORY)
    validate_archive(folder/ARCHIVE)
    return manifest

def incoming_clear(ftp):
    try:names={Path(name.rstrip('/')).name for name in ftp.nlst()}
    except Exception:raise RuntimeError('Aminet incoming listing is unreadable; no upload attempted') from None
    if names.intersection((ARCHIVE,README)):raise ValueError('Aminet incoming already contains bitskim.lha/readme; inspect the pending submission before uploading')

def preflight(folder,root=ROOT,ftp_factory=ftplib.FTP,published=False):
    manifest=check(folder,root,published)
    if (folder/'upload-receipt.json').exists():raise ValueError('Review the existing Aminet upload receipt instead of automatically retrying')
    with ftp_factory() as ftp:
        ftp.connect(HOST,21,timeout=30);ftp.login('anonymous',contact(manifest['uploader']));ftp.cwd('/new');incoming_clear(ftp)
        published_check(ftp,validate_readme((folder/README).read_text(encoding='ascii'),manifest['uploader'],manifest['version'],CATEGORY),CATEGORY,ARCHIVE,README)

def upload(folder,confirmed=False,root=ROOT,ftp_factory=ftplib.FTP,published=False):
    if not confirmed:raise ValueError('No upload performed. Add --confirm-upload only when ready to submit publicly to Aminet.')
    manifest=check(folder,root,published);receipt=folder/'upload-receipt.json'
    if receipt.exists():raise ValueError('This submission already has an upload attempt receipt; review it instead of automatically retrying')
    state={'host':HOST,'directory':'/new','completed':[],'status':'starting','files':manifest['files']}
    def save():receipt.write_text(json.dumps(state,indent=2)+'\n')
    attempted=False
    try:
        with ftp_factory() as ftp:
            ftp.connect(HOST,21,timeout=30);ftp.login('anonymous',contact(manifest['uploader']));ftp.cwd('/new');incoming_clear(ftp)
            state['previous_publication']=published_check(ftp,validate_readme((folder/README).read_text(encoding='ascii'),manifest['uploader'],manifest['version'],CATEGORY),CATEGORY,ARCHIVE,README)
            state['submitted_at']=datetime.now(timezone.utc).isoformat()
            save();attempted=True
            for name in (ARCHIVE,README):
                with (folder/name).open('rb') as stream:ftp.storbinary('STOR '+name,stream)
                state['completed'].append(name);save()
        state['status']='transferred-awaiting-aminet-review';save()
        print('Transferred archive and readme to Aminet incoming; this does not confirm publication.')
    except Exception:
        if not attempted:raise
        state['status']='failed-may-be-partial';save()
        raise RuntimeError('Aminet upload failed and may be partial. Review upload-receipt.json and the incoming server before retrying.') from None

def template(root=ROOT):
    path=output_dir(root) / 'aminet/bitskim.readme.template';path.parent.mkdir(parents=True,exist_ok=True)
    # Deliberately not named .readme: no invented uploader identity is submitted.
    example=readme('SET-YOUR-EMAIL@example.invalid').replace('SET-YOUR-EMAIL@example.invalid','<YOUR REAL EMAIL REQUIRED>')
    with path.open('w',encoding='ascii',newline='\n') as stream:stream.write(example)
    return path

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['template','prepare','check','upload']);p.add_argument('--uploader');p.add_argument('--author',default='BitSkim contributors');p.add_argument('--confirm-upload',action='store_true');p.add_argument('--replaces',action='append',default=[],help='Exact obsolete BitSkim archive path; repeat as needed');a=p.parse_args()
    if a.replaces and a.action!='prepare':p.error('--replaces is for prepare; upload uses the reviewed readme')
    folder=output_dir(ROOT) / 'aminet'
    if a.action=='template':print(template())
    elif a.action=='prepare':prepare(a.uploader,a.author,replaces=a.replaces)
    elif a.action=='check':check(folder);print('Aminet submission checks passed; no network connection made.')
    else:upload(folder,a.confirm_upload)
if __name__=='__main__':
    try:main()
    except (ValueError,RuntimeError,KeyError,OSError) as error:raise SystemExit(str(error))
