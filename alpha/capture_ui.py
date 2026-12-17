"""Smoke test the packaged real UI; no model, microphone or tool actions."""
import json
import os
from pathlib import Path
import sys


def main():
    root = Path(sys.argv[1]).resolve()
    output = Path(sys.argv[2]).resolve()
    output.mkdir(parents=True, exist_ok=True)
    os.chdir(root)
    sys.path.insert(0, str(root))
    from core.paths import assert_isolated_install, api_keys_file
    from core.assistant_profiles import initialize_profiles
    assert_isolated_install()
    if api_keys_file().exists():
        raise RuntimeError('Expected fresh extracted application without user configuration')
    # Actual desktop entry imports, with no provider worker started.
    import main as desktop
    from PyQt6.QtTest import QTest
    from PyQt6.QtCore import qVersion
    profiles = initialize_profiles()
    assert len(profiles) == 6
    ui = desktop.JarvisUI('face.png')
    win = ui._win
    win.resize(1440, 900)
    QTest.qWait(1800)
    assert win.isVisible()
    assert win.grab().save(str(output / '01-first-launch.png'))
    # Complete the setup gate using a synthetic local-only config; no actual key.
    from memory.config_manager import update_config
    update_config(os_system='Windows', local_only=True)
    if win._overlay is not None:
        win._overlay.hide()
        win._overlay = None
    win._ready = win._check_config()
    assert win._ready
    QTest.qWait(1000)
    assert win.grab().save(str(output / '02-desktop.png'))
    report = {'platform': sys.platform, 'qt': qVersion(), 'title': win.windowTitle(),
              'visible': win.isVisible(), 'profiles_on_disk': len(profiles),
              'model_audio_tested': False, 'capture': 'Qt QWidget.grab'}
    (output / 'report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    win.close()
    ui._app.processEvents()
    print(json.dumps(report), flush=True)


if __name__ == '__main__':
    main()
