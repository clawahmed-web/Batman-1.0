import os, sys, shutil, ast
from pathlib import Path
HERE=Path(__file__).resolve().parent
APP=Path(os.environ['LOCALAPPDATA'])/'Mark-LVIII'/'app'
GUI=APP/'gui'; BACKUP=APP/'avatar_manager_backup_v1'
H='        if self.hud_style == "deck":\n            gx, gy, r = self.core_geometry()\n'
HR='        from gui.avatar_manager import paint_custom\n        if paint_custom(self, p, cx, band_t, W, band_h):\n            pass\n        elif self.hud_style == "deck":\n            gx, gy, r = self.core_geometry()\n'
W='        ov.centre_picked.connect(self._set_hud_style)\n'
WR='        from gui.avatar_manager import add_button\n        add_button(self, ov)\n'+W

def patch(text, old, new):
    if new in text: return text
    if text.count(old)!=1: raise ValueError('Unsupported MARK version: expected exact unique source anchor')
    out=text.replace(old,new,1); ast.parse(out); return out

def main():
    paths=[GUI/'hud.py',GUI/'window.py']; addon=GUI/'avatar_manager.py'
    if not all(p.is_file() for p in paths): raise RuntimeError('MARK GUI files not found: '+str(GUI))
    if '--undo' in sys.argv:
        if not all((BACKUP/p.name).is_file() for p in paths): raise RuntimeError('Backups missing')
        for p in paths: shutil.copy2(BACKUP/p.name,p)
        if addon.exists(): addon.unlink()
        print('Original HUD restored. Avatar settings retained.'); return
    changes=[patch(p.read_text(encoding='utf-8'),old,new) for p,old,new in zip(paths,[H,W],[HR,WR])]
    source=(HERE/'avatar_manager.py').read_text(encoding='utf-8'); ast.parse(source)
    BACKUP.mkdir(exist_ok=True)
    for p in paths:
        if not (BACKUP/p.name).exists(): shutil.copy2(p,BACKUP/p.name)
    try:
        addon.write_text(source,encoding='utf-8')
        for p,s in zip(paths,changes): p.write_text(s,encoding='utf-8')
    except Exception:
        for p in paths: shutil.copy2(BACKUP/p.name,p)
        raise
    print('Avatar Manager installed. Open MARK > LOOK > AVATAR MANAGER.')
if __name__=='__main__':
    try: main()
    except Exception as e: print('INSTALL FAILED:',e); sys.exit(1)
