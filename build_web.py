"""Build a portable, single-file browser launcher without downloading a dependency."""
from pathlib import Path
import sys
import zipfile

def build(output):
    src=Path(__file__).resolve().parent
    files=['engine.py','reply_language.py','tanglish.py','vault.py','web_server.py','web/app.js','web/app.css','web/vault.js',
           'web/scenery.js','web/index.html','web/icon.svg']
    with output.open('wb') as out:
        out.write(b'#!/usr/bin/env python3\n')
        with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as zipapp:
            for name in files:
                zipapp.write(src/name,name)
            zipapp.writestr('__main__.py',"""import sys
from pathlib import Path
extra=Path.home()/'.local/share/nila/web-venv/lib'/f'python{sys.version_info.major}.{sys.version_info.minor}'/'site-packages'
if extra.is_dir():
    sys.path.append(str(extra))
try:
    import web_server
except ImportError as error:
    print('Nila Web requires the packages installed with Nila Desktop.')
    print('sudo apt install python3-google-auth python3-cryptography python3-requests python3-pyqt6 poppler-utils')
    raise SystemExit(str(error))
web_server.main()
""")
    output.chmod(0o700)
    with zipfile.ZipFile(output) as z:
        assert not z.testzip()
        assert all(z.read(name)==(src/name).read_bytes() for name in files)
    print(output.resolve())

if __name__=='__main__':
    build(Path(sys.argv[1] if len(sys.argv)>1 else 'Nila-Web.pyz'))
