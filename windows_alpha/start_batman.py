"""Start the unmodified A02 application inside BATMAN.exe."""
from pathlib import Path
import os
import runpy
import sys
import traceback

runtime = Path(__file__).resolve().parent
app = runtime.parent / 'app'


def start():
    # Optional tools spawn sys.executable with -m. They must never relaunch the GUI.
    sys.executable = sys._base_executable = str(runtime / 'python.exe')
    if not sys.flags.isolated or not Path(sys.prefix).samefile(runtime):
        raise RuntimeError('Expected the isolated portable Python runtime')
    if any(not Path(entry).resolve().is_relative_to(runtime.parent) for entry in sys.path):
        raise RuntimeError('Unexpected external Python import path')
    sys.path.insert(0, str(app))
    os.chdir(app)
    from core.paths import assert_isolated_install, data_dir
    assert_isolated_install()
    if not data_dir().samefile(app):
        raise RuntimeError('Unexpected application storage path')
    runpy.run_path(str(app / 'main.py'), run_name='__main__')


if __name__ == '__main__':
    try:
        start()
    except Exception:
        # A windowed process has no console. Keep a local traceback, never a chat log.
        (runtime.parent / 'startup-error.txt').write_text(traceback.format_exc(), encoding='utf-8')
        raise
