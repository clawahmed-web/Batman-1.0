"""Personal-use installer for the unmodified FatihMakes MARK LVIII repository."""
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

URL = 'https://github.com/FatihMakes/Mark-LVIII/archive/refs/heads/main.zip'


def extract_source(archive, destination):
    with zipfile.ZipFile(archive) as z:
        for info in z.infolist():
            target = (destination / info.filename).resolve()
            if not target.is_relative_to(destination.resolve()):
                raise ValueError('Unsafe archive path')
            if (info.external_attr >> 16) & 0o170000 == 0o120000:
                raise ValueError('Archive contains a symbolic link')
        z.extractall(destination)
    source = destination / 'Mark-LVIII-main'
    for filename in ('setup.py', 'main.py', 'requirements.txt', 'LICENSE'):
        if not (source / filename).is_file():
            raise ValueError(f'Incomplete repository: {filename}')
    return source


def run(*args, cwd=None):
    subprocess.run([str(arg) for arg in args], cwd=cwd, check=True)


def main():
    if os.name != 'nt':
        raise RuntimeError('This installer targets Windows 10/11.')
    if not (3, 11) <= sys.version_info[:2] <= (3, 13):
        raise RuntimeError('Install Python 3.11, 3.12 or 3.13 first.')
    base = Path(os.environ['LOCALAPPDATA']) / 'Mark-LVIII'
    base.mkdir(parents=True, exist_ok=True)
    source = base / 'app'
    if not source.exists():
        print('Downloading official source...', flush=True)
        with tempfile.TemporaryDirectory(dir=base) as tmp:
            tmp = Path(tmp)
            archive = tmp / 'source.zip'
            urllib.request.urlretrieve(URL, archive)
            extracted = extract_source(archive, tmp / 'extract')
            shutil.move(str(extracted), str(source))
    else:
        print('Existing source preserved. Reusing installation.', flush=True)
    if not all((source / f).is_file() for f in ('setup.py', 'main.py', 'requirements.txt', 'LICENSE')):
        raise RuntimeError(f'Incomplete existing installation: {source}')
    env = base / 'venv'
    python = env / 'Scripts' / 'python.exe'
    if not python.exists():
        run(sys.executable, '-m', 'venv', env)
    print('Installing official dependencies...', flush=True)
    run(python, 'setup.py', cwd=source)
    run(python, '-m', 'pip', 'check', cwd=source)
    from bridge_install import install_bridge
    install_bridge(base)
    launcher = base / 'Launch-Mark.cmd'
    launcher.write_text('@echo off\ncd /d "%~dp0app"\nset "PYTHONUTF8=1"\n"%~dp0venv\\Scripts\\python.exe" main.py\nif errorlevel 1 pause\n', encoding='ascii')
    # Use an environment variable to pass the path without embedding it in PowerShell code.
    os.environ['MARK_LAUNCHER'] = str(launcher)
    script = "$s=New-Object -ComObject WScript.Shell; $d=[Environment]::GetFolderPath('Desktop'); $l=$s.CreateShortcut((Join-Path $d 'MARK LVIII.lnk')); $l.TargetPath=$env:MARK_LAUNCHER; $l.WorkingDirectory=(Split-Path $env:MARK_LAUNCHER); $l.Save()"
    try:
        run('powershell.exe', '-NoProfile', '-NonInteractive', '-Command', script)
    except (OSError, subprocess.CalledProcessError):
        print(f'Shortcut creation failed. Run {launcher} directly.')
    print(f'Launch: {launcher}')


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print(f'INSTALL FAILED: {exc}', file=sys.stderr)
        sys.exit(1)
