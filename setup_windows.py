"""Per-user setup. Run via Install.cmd. Requires CPython 3.12 x64 and Windows."""
import hashlib
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import urllib.request
import venv

KIT = Path(__file__).resolve().parent
BASE = Path(os.environ['LOCALAPPDATA']) / 'AllInOneResolve'
SCRIPTS = Path(os.environ['APPDATA']) / 'Blackmagic Design' / 'DaVinci Resolve' / 'Support' / 'Fusion' / 'Scripts' / 'Utility'
PY = BASE / 'runtime' / 'Scripts' / 'python.exe'
MODEL = BASE / 'models' / 'isnet-general-use.onnx'
DIGEST = '60920e99c45464f2ba57bee2ad08c919a52bbf852739e96947fbb4358c0d964a'
DOWNLOAD = 'https://github.com/danielgatis/rembg/releases/download/v0.0.0/isnet-general-use.onnx'


def valid(file):
    if not file.is_file():
        return False
    with file.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest() == DIGEST


def install():
    if sys.version_info[:2] != (3, 12) or struct.calcsize('P') != 8:
        raise RuntimeError('Install 64-bit Python 3.12 from python.org first.')
    if not shutil.which('node.exe'):
        print('For YouTube support, install Node.js 24 LTS from nodejs.org and restart Resolve.')
    scripts = list((KIT / 'resolve').glob('*.lua'))
    if len(scripts) != 2:
        raise RuntimeError('Extract the complete kit first.')
    for file in scripts:
        target = SCRIPTS / file.name
        if target.exists() and not target.read_bytes().startswith(b'-- AllInOneResolve |'):
            raise RuntimeError('Another script already uses this name. No changes made to ' + str(target))
    print('1/4   Preparing All in One for this Windows account…', flush=True)
    for directory in [BASE / 'app', BASE / 'bin', MODEL.parent]:
        directory.mkdir(parents=True, exist_ok=True)
    if not PY.is_file():
        venv.create(BASE / 'runtime', with_pip=True)
    subprocess.run([str(PY), '-Es', '-m', 'pip', 'install', '--disable-pip-version-check',
                    '--no-cache-dir', '--only-binary=:all:', '-r', str(KIT / 'requirements.txt')], check=True)
    print('2/4   Checking FFmpeg and local image dependencies…', flush=True)
    code = ('import imageio_ffmpeg, onnxruntime, numpy, PIL, yt_dlp, PySide6.QtWidgets, PySide6.QtSvg, '
            'cv2, faster_whisper; '
            'print(imageio_ffmpeg.get_ffmpeg_exe())')
    ffmpeg = Path(subprocess.check_output([str(PY), '-Is', '-X', 'utf8', '-c', code],
                                          encoding='utf-8').strip())
    link = BASE / 'bin' / 'ffmpeg.exe'
    if not link.is_file() or not link.samefile(ffmpeg):
        if link.is_file():
            link.unlink()
        try:
            link.hardlink_to(ffmpeg)
        except OSError:
            shutil.copy2(ffmpeg, link)
    subprocess.run([str(link), '-version'], check=True, stdout=subprocess.DEVNULL)
    print('3/4   Verifying the IS-Net model…', flush=True)
    if not valid(MODEL):
        partial = MODEL.with_suffix('.part')
        try:
            with urllib.request.urlopen(DOWNLOAD, timeout=120) as src, partial.open('wb') as dst:
                total = 0
                while block := src.read(1024 * 1024):
                    dst.write(block)
                    total += len(block)
                    print(f'\rDownloading model   {total / 1000000:.0f} / 179 MB', end='', flush=True)
            print()
            if not valid(partial):
                raise RuntimeError('Model verification failed. Run setup again.')
            partial.replace(MODEL)
        finally:
            partial.unlink(missing_ok=True)
    print('4/4   Installing launcher and Resolve scripts…', flush=True)
    for file in (KIT / 'app').glob('*.py'):
        shutil.copy2(file, BASE / 'app' / file.name)
    shutil.copytree(KIT / 'app' / 'fonts', BASE / 'app' / 'fonts', dirs_exist_ok=True)
    launcher = KIT / 'All in One.exe'
    if launcher.is_file():
        shutil.copy2(launcher, BASE / 'All in One.exe')
    else:
        # GitHub source archives contain only the launcher source and original icon.
        compiler = Path(os.environ['WINDIR']) / 'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
        subprocess.run([str(compiler), '/nologo', '/target:winexe', '/out:' + str(BASE/'All in One.exe'),
                        '/win32icon:' + str(KIT / 'build' / 'icon.ico'), '/reference:System.Windows.Forms.dll',
                        str(KIT / 'build' / 'Launcher.cs')], cwd=KIT, check=True)
    SCRIPTS.mkdir(parents=True, exist_ok=True)
    for file in scripts:
        shutil.copy2(file, SCRIPTS / file.name)
    prefs = BASE / 'preferences.ini'
    if not prefs.exists():
        # On systems with a nearly full system disk, prefer a roomier fixed media drive.
        import ctypes
        other = Path('D:/')
        if (ctypes.windll.kernel32.GetDriveTypeW('D:\\') == 3 and shutil.disk_usage(BASE).free < 15 * 1024**3
                and shutil.disk_usage(other).free > 25 * 1024**3):
            prefs.write_text('[General]\nfolder=D:/All in One\n', encoding='utf-8')
    print('Installed at', BASE)
    print('Resolve scripts at', SCRIPTS)


if __name__ == '__main__':
    try:
        install()
    except (OSError, RuntimeError, subprocess.CalledProcessError) as error:
        print('\nSetup error:', error, file=sys.stderr)
        sys.exit(1)
