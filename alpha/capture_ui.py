"""Smoke test the packaged real UI; no model, microphone or tool actions."""
import json
import os
from pathlib import Path
import sys


def capture_appearance(win, output):
    """Exercise the same LOOK, FACE and DONE buttons a user can click."""
    from PyQt6.QtCore import Qt
    from PyQt6.QtTest import QTest
    from PyQt6.QtWidgets import QPushButton
    from memory.config_manager import get_hud_style, load_api_keys

    def click(parent, label):
        choices = [b for b in parent.findChildren(QPushButton)
                   if b.text() == label and b.isVisible() and b.isEnabled()]
        if len(choices) != 1:
            raise RuntimeError(f'Expected one visible {label} button, got {len(choices)}')
        QTest.mouseClick(choices[0], Qt.MouseButton.LeftButton)
        QTest.qWait(350)

    click(win._dock, 'LOOK')
    panel = win._appearance_overlay
    if panel is None or not panel.isVisible():
        raise RuntimeError('Missing appearance panel')
    click(panel, 'FACE')
    if win.hud._avatar is None or win.hud.hud_style != 'face' or get_hud_style() != 'face':
        raise RuntimeError('FACE renderer or saved selection missing')
    # Try a different built-in colour in each clean CI copy.
    colours = {'run-1': 'ICE', 'run-2': 'VIOLET', 'run-3': 'GOLD'}
    colour = colours.get(output.name, 'ICE')
    swatch = next(b for b in panel._swatches if b.name == colour)
    if not swatch.isVisible() or not swatch.isEnabled():
        raise RuntimeError(f'{colour} swatch unavailable')
    QTest.mouseClick(swatch, Qt.MouseButton.LeftButton)
    QTest.qWait(500)
    if load_api_keys().get('ui_color', '').lower() != swatch.hex.lower():
        raise RuntimeError('Accent was not persisted')
    if not win.grab().save(str(output / '03-appearance.png')):
        raise RuntimeError('Failed to capture appearance panel')
    click(panel, 'DONE')
    QTest.qWait(650)
    if win._appearance_overlay is not None or not win.isVisible():
        raise RuntimeError('Panel did not close normally')
    if not win.grab().save(str(output / '04-face.png')):
        raise RuntimeError('Failed to capture face mode')
    return {'renderer': type(win.hud._avatar).__name__, 'style': get_hud_style(),
            'accent': colour, 'saved': True}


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
    # Built-in profiles may grow; assert required identities, not a stale count.
    required_profiles = {"alfred", "jarvis", "edith", "friday", "ultron", "vision", "karen"}
    assert required_profiles <= set(profiles)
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
    appearance = capture_appearance(win, output)
    report = {'appearance': appearance, 'platform': sys.platform, 'qt': qVersion(), 'title': win.windowTitle(),
              'visible': win.isVisible(), 'profiles_on_disk': len(profiles),
              'model_audio_tested': False, 'capture': 'Qt QWidget.grab'}
    (output / 'report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    win.close()
    ui._app.processEvents()
    print(json.dumps(report), flush=True)


if __name__ == '__main__':
    main()
