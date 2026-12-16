import os, tempfile, unittest, importlib.util, sys
from pathlib import Path
from unittest.mock import patch
import install_avatar as mod
class Tests(unittest.TestCase):
    def test_hud(self):
        s='def f():\n'+mod.H+'        return None\n'; result=mod.patch(s,mod.H,mod.HR); self.assertIn('paint_custom',result); self.assertEqual(mod.patch(result,mod.H,mod.HR),result)
    def test_window(self):
        s='def f():\n'+mod.W; self.assertIn('add_button',mod.patch(s,mod.W,mod.WR))
    def test_reject_unknown(self):
        with self.assertRaises(ValueError): mod.patch('pass',mod.H,mod.HR)
    def test_reject_duplicate(self):
        with self.assertRaises(ValueError): mod.patch(mod.H*2,mod.H,mod.HR)
    def test_install_restore(self):
        with tempfile.TemporaryDirectory() as tmp:
            app=Path(tmp); gui=app/'gui'; gui.mkdir(); backup=app/'backup'; h='def f():\n'+mod.H+'        return None\n'; w='def f():\n'+mod.W
            (gui/'hud.py').write_text(h); (gui/'window.py').write_text(w)
            with patch.multiple(mod,APP=app,GUI=gui,BACKUP=backup), patch.object(sys,'argv',['install']):
                mod.main(); mod.main(); self.assertTrue((gui/'avatar_manager.py').exists()); self.assertIn('paint_custom',(gui/'hud.py').read_text())
                sys.argv.append('--undo'); mod.main(); self.assertEqual((gui/'hud.py').read_text(),h); self.assertEqual((gui/'window.py').read_text(),w); self.assertFalse((gui/'avatar_manager.py').exists())
if __name__=='__main__': unittest.main()
