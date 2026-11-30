"""Reuse the app's existing 16-colour icon in native Windows 3.x resources."""
import re
import struct
import subprocess
from pathlib import Path

def icon32(source, destination):
    data = Path(source).read_bytes()
    for i in range(struct.unpack_from('<H', data, 4)[0]):
        entry = struct.unpack_from('<BBBBHHII', data, 6 + i * 16)
        if entry[:2] == (32, 32) and entry[5] == 4:
            Path(destination).write_bytes(struct.pack('<HHH',0,1,1) + struct.pack('<BBBBHHII',*entry[:6],entry[6],22) + data[entry[7]:entry[7]+entry[6]])
            return
    raise ValueError('Expected the existing 32x32, 16-colour BitSkim icon')

def bind_resources(root, binaries, env, output, image, version, description):
    if not re.fullmatch(r'\d+\.\d+(?:\.\d+){0,2}',version):
        raise ValueError('Windows resource version must have two to four numeric components')
    icon = output / (image.stem + '.ico')
    icon32(root/'assets/icons/BitSkim-Windows-Classic.ico',icon)
    parts = version.split('.') + ['0'] * 4
    resource = output / (image.stem + '.rc')
    resource.write_text('#include <windows.h>\n1 ICON "'+icon.as_posix()+'"\n1 VERSIONINFO\n FILEVERSION '+','.join(parts[:4])+'\n PRODUCTVERSION '+','.join(parts[:4])+'''\nBEGIN
 BLOCK "StringFileInfo"
 BEGIN
  BLOCK "040904b0"
  BEGIN
   VALUE "FileDescription", "'''+description+'''\\0"
   VALUE "FileVersion", "'''+version+'''\\0"
   VALUE "ProductName", "BitSkim\\0"
  END
 END
 BLOCK "VarFileInfo"
 BEGIN
  VALUE "Translation", 0x0409, 0x04b0
 END
END
''')
    compiled = resource.with_suffix('.res')
    subprocess.run([str(binaries/'wrc'),'-q','-bt=windows','-r','-fo='+str(compiled),str(resource)],cwd=output,env=env,check=True)
    # Retain the linker's segment order while attaching native resources.
    subprocess.run([str(binaries/'wrc'),'-q','-bt=windows','-s0',str(compiled),str(image)],cwd=output,env=env,check=True)
