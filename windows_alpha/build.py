"""Package a fresh verified A02 tree with the current clean Windows venv."""
import hashlib
import json
from pathlib import Path
import platform
import re
import shutil
import struct
import sys
from tempfile import TemporaryDirectory
import zipfile

from alpha.verify_alpha import extract_verified

HERE = Path(__file__).resolve().parent
FOLDER = 'BATMAN-Alpha'
REQUIRED = (
    'BATMAN.exe', 'app/main.py', 'app/LICENSE', 'app/core/prompt.txt',
    'app/core/face_model.obj', 'app/config/jarvis.ico', 'app/dashboard/static/app.html',
    'app/locales/en.json', 'app/actions/desktop.py', 'app/core/assistant_profiles.py',
    'app/core/profile_voice_store.py',
    'app/core/avatar_creator_installer.py',
    'app/core/avatar_model_store.py', 'app/core/avatar_creator_server.py',
    'app/gui/avatar_creator.py', 'app/dashboard/static/avatar_preview.html',
    'app/dashboard/static/avatar_studio.html',
    'app/dashboard/static/avatar/avatar_real.glb',
    'app/dashboard/static/avatar/draco/draco_decoder.wasm',
    'app/dashboard/static/avatar/skins/skin_young_caucasian_male.jpg',
    'app/models/hands/NOTICE.md', 'app/models/face/NOTICE.md',
    'runtime/python312.dll', 'runtime/python3.dll', 'runtime/python.exe',
    'runtime/pythonw.exe', 'runtime/LICENSE.txt', 'runtime/vcruntime140.dll',
    'runtime/python312._pth', 'runtime/start_batman.py', 'runtime/DLLs/_ssl.pyd',
    'runtime/Lib/encodings/__init__.py', 'runtime/Lib/site-packages/PyQt6/QtCore.pyd',
    'runtime/Lib/site-packages/PyQt6/Qt6/plugins/platforms/qwindows.dll',
    'runtime/Lib/site-packages/PyQt6/QtWebEngineCore.pyd',
    'runtime/Lib/site-packages/PyQt6/QtWebEngineWidgets.pyd',
    'runtime/Lib/site-packages/PyQt6/Qt6/bin/QtWebEngineProcess.exe',
    'runtime/Lib/site-packages/PyQt6/Qt6/resources/qtwebengine_resources.pak',
    'runtime/Lib/site-packages/sounddevice.py', 'runtime/Lib/site-packages/numpy/__init__.py',
    'README.txt', 'dependencies.txt', 'BUILD.json',
    'vendor/avatar_creator/install.json',
    'vendor/avatar_creator/LICENSE',
    'vendor/avatar_creator/web/editor/index.html',
    'vendor/avatar_creator/web/assets/index.json',
)

# The pinned avatar creator pack ships inside the package so the Avatar Studio
# opens with no download and no separate install step.
VENDOR_AVATAR = ('vendor', 'avatar_creator')


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def check_launcher(path):
    with path.open('rb') as f:
        if f.read(2) != b'MZ':
            raise ValueError('Missing Windows launcher')
        f.seek(60)
        offset = int.from_bytes(f.read(4), 'little')
        f.seek(offset)
        if f.read(6) != b'PE\x00\x00\x64\x86':
            raise ValueError('Expected x64 executable')
        f.seek(offset + 24)
        if f.read(2) != b'\x0b\x02':
            raise ValueError('Expected PE32+')
        f.seek(offset + 24 + 68)
        if f.read(2) != b'\x02\x00':
            raise ValueError('Expected Windows GUI subsystem')


def copy_runtime(base, env, target):
    if base.resolve() == env.resolve():
        raise ValueError('Build in a clean virtual environment')
    target.mkdir()
    for name in ('python.exe', 'pythonw.exe', 'python312.dll', 'python3.dll', 'LICENSE.txt'):
        shutil.copyfile(base / name, target / name)
    for dll in base.glob('vcruntime*.dll'):
        shutil.copyfile(dll, target / dll.name)
    skip = shutil.ignore_patterns('__pycache__', '*.pyc', '*.pyo', 'site-packages')
    for folder in ('DLLs', 'Lib'):
        shutil.copytree(base / folder, target / folder, ignore=skip)
    packages = Path('Lib/site-packages')
    shutil.copytree(env / packages, target / packages,
                    ignore=shutil.ignore_patterns('__pycache__', '*.pyc', '*.pyo'))
    # Only this distribution may supply Python imports. Let site process pywin32.pth.
    (target / 'python312._pth').write_text(
        'Lib\nDLLs\nLib/site-packages\nimport site\n', encoding='ascii')
    shutil.copyfile(HERE / 'start_batman.py', target / 'start_batman.py')


def archive(root, output):
    for name in REQUIRED:
        p = root / name
        if not p.is_file() or not p.stat().st_size:
            raise ValueError(f'Missing asset {name}')
    check_launcher(root / 'BATMAN.exe')
    files = {}
    seen = set()
    for p in sorted(root.rglob('*')):
        if p.is_symlink() or not p.resolve().is_relative_to(root.resolve()):
            raise ValueError(f'Unsafe path {p}')
        if not p.is_file():
            continue
        name = p.relative_to(root).as_posix()
        if (name.casefold() in seen or p.name.casefold() in
                {'api_keys.json', 'batman_profiles.json', 'startup-error.txt', '.env',
                 'pyvenv.cfg', 'sha256.json'} or p.suffix.lower() in {'.pyc', '.pyo'}):
            raise ValueError(f'Unexpected runtime file {name}')
        seen.add(name.casefold())
        files[name] = sha(p)
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=5) as z:
        for name in files:
            z.write(root / name, FOLDER + '/' + name)
        z.writestr(FOLDER + '/SHA256.json', json.dumps(files, indent=2))
    with zipfile.ZipFile(output) as z:
        if z.testzip() is not None:
            raise ValueError('Corrupt ZIP')
    digest = sha(output)
    output.with_suffix('.zip.sha256').write_text(f'{digest}  {output.name}\n', encoding='ascii')
    print(f'{len(files)} files, {output.stat().st_size} bytes, SHA256 {digest}')


def bundle_avatar_pack(root):
    """Copy the pinned, checksum-verified avatar creator pack into the package."""
    source = Path('dist/avatar_creator')
    if not source.is_dir():
        raise ValueError('Bundled avatar creator pack missing: dist/avatar_creator')
    marker = source / 'install.json'
    if not marker.is_file():
        raise ValueError('Bundled avatar creator pack has no install.json marker')
    target = root.joinpath(*VENDOR_AVATAR)
    shutil.copytree(source, target)


def build(revision):
    if (sys.platform != 'win32' or sys.version_info[:2] != (3, 12)
            or struct.calcsize('P') != 8 or platform.machine().lower() not in ('amd64', 'x86_64')):
        raise RuntimeError('Use CPython 3.12 on Windows x64')
    if not re.fullmatch('[0-9a-f]{40}', revision):
        raise ValueError('Source revision required')
    with TemporaryDirectory(dir='.') as tmp:
        source = Path('dist/BATMAN-Alpha-source.zip')
        root = Path(tmp) / FOLDER
        fresh = extract_verified(source, Path(tmp) / 'fresh')
        root.mkdir()
        (fresh / 'app').rename(root / 'app')
        copy_runtime(Path(sys.base_prefix), Path(sys.prefix), root / 'runtime')
        for name in ('BATMAN.exe', 'dependencies.txt'):
            shutil.copyfile(Path('dist') / name, root / name)
        shutil.copyfile(HERE / 'README.txt', root / 'README.txt')
        bundle_avatar_pack(root)
        info = dict(revision=revision, python=platform.python_version(),
                    source_sha256=sha(source), launcher_sha256=sha(root / 'BATMAN.exe'))
        (root / 'BUILD.json').write_text(json.dumps(info, indent=2), encoding='utf-8')
        archive(root, Path('dist/BATMAN-Alpha-A03-Windows-x64.zip'))


if __name__ == '__main__':
    build(sys.argv[1])
