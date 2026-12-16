"""Install the standalone bridge without overwriting the user's configuration."""
import os
import shutil
from pathlib import Path


def install_bridge(base):
    here = Path(__file__).resolve().parent
    plugins = base / 'app' / 'plugins'
    if not plugins.is_dir():
        raise RuntimeError('MARK plugins directory not found. Install MARK first.')
    target = plugins / 'external_api_bridge.py'
    if target.exists() and target.read_bytes() != (here / target.name).read_bytes():
        backup = target.with_suffix('.py.backup')
        if not backup.exists():
            shutil.copy2(target, backup)
    shutil.copy2(here / target.name, target)
    config = base / 'bridge-services.json'
    if not config.exists():
        shutil.copy2(here / 'bridge-services.example.json', config)
    print(f'External API Bridge installed. Configure {config} and restart MARK.')

if __name__ == '__main__':
    install_bridge(Path(os.environ['LOCALAPPDATA']) / 'Mark-LVIII')
