#!/usr/bin/env python3
"""Build isolated installer lifecycle fixtures, never a public release installer."""
from pathlib import Path
from zipfile import ZipFile
import argparse,io,os,shutil,subprocess,tarfile
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--makensis',default=os.environ.get('MAKENSIS','makensis'))
 p.add_argument('--old-ref',default='0.2')
 p.add_argument('--old-archive',type=Path)
 a=p.parse_args();out=ROOT/'build/windows-installer-review';out.mkdir(parents=True,exist_ok=True)
 stage=ROOT/'work/windows-installer-review';stage.mkdir(parents=True,exist_ok=True)
 old=stage/'old';new=stage/'new'
 for folder in (old,new):
  if folder.exists():shutil.rmtree(folder)
  folder.mkdir()
 raw=subprocess.check_output(['git','archive',a.old_ref],cwd=ROOT)
 with tarfile.open(fileobj=io.BytesIO(raw)) as archive:
  for member in archive.getmembers():
   path=Path(member.name)
   if path.is_absolute() or '..' in path.parts or not (member.isdir() or member.isfile()):raise ValueError('Unsafe baseline archive member')
   target=old/path
   if member.isdir():target.mkdir(parents=True,exist_ok=True)
   else:target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(archive.extractfile(member).read())
 baseline=(old/'VERSION').read_text().strip(); current=(ROOT/'VERSION').read_text().strip()
 if baseline not in ('0.1','0.2') or current!='0.3':raise ValueError('Review supports published 0.1/0.2 to development 0.3 only')
 old_archive=a.old_archive or ROOT/('outputs/BitSkim-'+baseline+'-Windows10-x64.zip')
 for name in ('assets','docs','installers'):shutil.copytree(ROOT/name,new/name)
 for name in ('LICENSE','THIRD-PARTY-NOTICES.MD'):shutil.copy2(ROOT/name,new/name)
 for folder in (old,new):(folder/'build/windows').mkdir(parents=True,exist_ok=True);(folder/'build/provenance').mkdir(parents=True,exist_ok=True)
 with ZipFile(old_archive) as archive:
  for src,dest in [('BitSkim/BitSkim.exe','build/windows/BitSkim.exe'),('BitSkim/Tools/BitSkim-CoreCheck.exe','build/windows/BitSkim-CoreCheck.exe'),('BitSkim/BUILD-PROVENANCE.json','build/provenance/windows.json')]:
   (old/dest).write_bytes(archive.read(src))
 for name in ('BitSkim.exe','BitSkim-CoreCheck.exe'):shutil.copy2(ROOT/'build/windows'/name,new/'build/windows'/name)
 shutil.copy2(ROOT/'build/provenance/windows.json',new/'build/provenance/windows.json')
 for version,folder in [(baseline,old),(current,new)]:
  script=folder/'installers/windows/BitSkim.nsi';text=script.read_text()
  # Exercise selecting the optional desktop shortcut, without changing release defaults.
  text=text.replace('Section /o "Desktop shortcut"','Section "Desktop shortcut"')
  text=text.replace('VIAddVersionKey "ProductName" "BitSkim"','VIAddVersionKey "ProductName" "${PRODUCT}"')
  script.write_text(text)
  subprocess.run([a.makensis,'-V2','-DPRODUCT=BitSkimInstallerTest','-DAPP_MUTEX=Local\\BitSkimInstallerTest-'+version,'-DPREVIOUS_APP_MUTEX=Local\\BitSkimInstallerTest-0.1','-DEARLIER_APP_MUTEX=Local\\BitSkimInstallerTest-0.2','-DOUTPUT='+str(out/('InstallerReview-'+version+'.exe')),str(script)],check=True)
 shutil.copy2(ROOT/'tests/test-windows-installer.ps1',out/'test-windows-installer.ps1')
 shutil.copy2(ROOT/'tests/windows-wizard-review.ps1',out/'windows-wizard-review.ps1')
 launcher='@echo off\r\npowershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0test-windows-installer.ps1" -OldSetup "%~dp0InstallerReview-{baseline}.exe" -Setup "%~dp0InstallerReview-{current}.exe" -Report "%~dp0installer-review.log"\r\necho Review complete. See installer-review.log beside this script.\r\npause\r\n'.format(baseline=baseline,current=current)
 (out/'Run-installer-review.cmd').write_bytes(launcher.encode('ascii'))
 interactive=launcher.replace('installer-review.log','wizard-review.log').replace('-Report ', '-Interactive -Report ')
 (out/'Run-wizard-review.cmd').write_bytes(interactive.encode('ascii'))
 print('Prepared isolated native installer review:',out)
if __name__=='__main__':main()
