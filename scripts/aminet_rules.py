"""BitSkim's machine-checkable Aminet rules; content rights still need review.

Sources: https://wiki.aminet.net/Uploading_instructions
         https://wiki.aminet.net/The_Readme_file
"""
from datetime import datetime, timezone
from pathlib import PurePosixPath
import re

MAX_COLUMNS = 76  # A little below Aminet's maximum of 78.
MAX_FILENAME = 30
ARCHITECTURE = 'm68k-amigaos >= 3.0.0'


def validate_names(archive, readme):
    for name in (archive, readme):
        if (not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*', name)
                or len(name) > MAX_FILENAME):
            raise ValueError('Aminet filenames must use letters/digits/._- and be at most 30 characters')
    if not archive.endswith('.lha') or readme != archive[:-4] + '.readme':
        raise ValueError('The BitSkim LHA and .readme must have identical base names and case')
    if re.search(r'\d', archive[:-4]):
        raise ValueError('Keep the version in the Aminet readme, not in the upload filename')


def fields(text):
    header, separator, body = text.partition('\n\n')
    if not separator or not body.strip():
        raise ValueError('Aminet readme needs a blank line between its headers and description')
    result = {}
    for line in header.splitlines():
        match = re.fullmatch(r'([A-Za-z][A-Za-z0-9-]*):[ \t]*(.*)', line)
        if not match or match[1] in result:
            raise ValueError('Aminet headers must be unique, one complete field per line')
        result[match[1]] = match[2].strip()
    return result


def replacements(value, category):
    if value is None:
        return []
    if isinstance(value, str):
        value = [part.strip() for part in value.split(';')]
    if not isinstance(value, (list, tuple)):
        raise ValueError('Aminet replacements must be a list of exact archive paths')
    result = []
    for path in value:
        if not isinstance(path, str):
            raise ValueError('Aminet replacement paths must be strings')
        name = PurePosixPath(path).name
        if (path != category + '/' + name or not name.lower().startswith('bitskim')
                or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*\.(?:lha|zip|run)', name)
                or len(name) > MAX_FILENAME):
            raise ValueError('Replaces: must name an exact BitSkim archive in ' + category + '; wildcards are not used')
        if path in result:
            raise ValueError('Duplicate Aminet replacement path')
        result.append(path)
    return result


def validate_readme(text, uploader, version, category):
    if (not text.endswith('\n') or any(ord(c) > 126 or (ord(c) < 32 and c != '\n') for c in text)
            or any(len(line) > MAX_COLUMNS for line in text.splitlines())):
        raise ValueError('Aminet readme must be ASCII/LF with lines of at most 76 columns')
    values = fields(text)
    if not text.startswith('Short:'):
        raise ValueError('Short: must be the first Aminet readme field')
    required = ('Short', 'Uploader', 'Type', 'Architecture', 'Version')
    if any(not values.get(key) for key in required):
        raise ValueError('Missing required Aminet field: ' + ', '.join(key for key in required if not values.get(key)))
    short = values['Short']
    if (len(short) > 40 or re.search(r'bitskim|\d+\.\d+|\bv(?:ersion)? *\d+|\b(?:amiga(?:os)?|m68k|ppc|morphos|aros|amithlon|powerup|warpup|windows|macos|linux|riscos|tos|dos)\b', short, re.I)):
        raise ValueError('Short: must describe the purpose in at most 40 characters, without app name, version or target platform')
    if values['Uploader'] != uploader or values['Type'] != category or values['Version'] != version:
        raise ValueError('Aminet Uploader, Type and Version must match the prepared submission')
    if values['Architecture'] != ARCHITECTURE:
        raise ValueError('BitSkim Aminet binaries require Architecture: ' + ARCHITECTURE)
    if 'Kurz' in values and (not values['Kurz'] or len(values['Kurz'])>40):
        raise ValueError('Kurz: must contain a German short description of at most 40 characters')
    if 'Distribution' in values and values['Distribution'] not in ('Aminet', 'NoCD'):
        raise ValueError('Aminet Distribution must be Aminet or NoCD, or omitted')
    replacements(values.get('Replaces'), category)
    if not re.search(r'^' + re.escape(version) + r'(?: - [^\n]+)?$', text.split('\n\n', 1)[1], re.M):
        raise ValueError('Aminet readme must clearly identify changes for this version')
    return values


def published_check(ftp, values, category, archive, readme, now=None):
    """Check public update state while the caller remains in /new; never STOR/DELE."""
    prefix = '/' + category + '/'
    try:
        names = {PurePosixPath(name.rstrip('/')).name for name in ftp.nlst('/' + category)}
    except Exception:
        raise RuntimeError('Cannot inspect published Aminet packages; no upload attempted') from None
    # Separate source/tools archives are not assumed to be obsolete application versions.
    old = {name for name in names if name != archive and
           re.fullmatch(r'bitskim(?:[-_.]?v?\d[\w.-]*)?\.(?:lha|zip|run)', name, re.I)}
    replacing = set(replacements(values.get('Replaces'), category))
    missing = {category + '/' + name for name in old} - replacing
    if missing:
        raise ValueError('Review older BitSkim packages and list obsolete ones in Replaces: ' + '; '.join(sorted(missing)))
    if replacing - {category + '/' + name for name in names}:
        raise ValueError('Replaces: names an archive not present in the published Aminet directory')
    prior = []
    for name in sorted(({archive} if archive in names else set()) | {PurePosixPath(path).name for path in replacing}):
        metadata_name = readme if name == archive else name.rsplit('.', 1)[0] + '.readme'
        content = bytearray()
        def consume(chunk):
            if len(content) + len(chunk) > 1024 * 1024:
                raise ValueError('Published Aminet readme is unexpectedly large')
            content.extend(chunk)
        try:
            ftp.retrbinary('RETR ' + prefix + metadata_name, consume)
            previous = fields(content.decode('latin-1')).get('Version')
        except Exception:
            raise RuntimeError('Cannot read the previous Aminet version for ' + name + '; no upload attempted') from None
        if not previous:
            raise ValueError('Previous Aminet package has no readable Version:; review it before updating')
        if previous.casefold() == values['Version'].casefold():
            raise ValueError('Aminet already has version ' + previous + '; use a different app version and document its changes')
        item = {'archive': name, 'version': previous}
        try:
            response = ftp.sendcmd('MDTM ' + prefix + name)
            stamp = datetime.strptime(response.removeprefix('213 ').strip(), '%Y%m%d%H%M%S').replace(tzinfo=timezone.utc)
            item['archive_modified_at'] = stamp.isoformat()
            age = ((now or datetime.now(timezone.utc)) - stamp).total_seconds()
            if age < 7 * 86400:
                print('Aminet recommends roughly weekly updates; ' + name + ' was modified less than seven days ago. Keep more frequent updates exceptional.')
        except Exception:
            print('Aminet archive date unavailable; review the roughly weekly update guideline manually.')
        prior.append(item)
    return prior
