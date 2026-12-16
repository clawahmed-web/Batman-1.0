import unittest, tempfile, json, sys, types, os
from pathlib import Path
from unittest.mock import patch
import mark_tools as t
import external_api_bridge as b
import install_patch as ip

class Tools(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name); self.ws=self.base/'Workspace'; self.ws.mkdir()
        self.cfg=self.base/'policy.json'; self.cfg.write_text(json.dumps({'workspace':str(self.ws),'model_read':False,'model_write':False,'direct_open_url':True}))
        for attr,val in [('BASE',self.base),('POLICY',self.cfg)]:
            p=patch.object(t,attr,val); p.start(); self.addCleanup(p.stop)
    def cmd(self,s): return t.command('/mark '+s)
    def test_help(self): self.assertIn('mkdir',self.cmd('help'))
    def test_mkdir(self): self.assertIn('status=done',self.cmd('mkdir "New Folder"')); self.assertTrue((self.ws/'New Folder').is_dir())
    def test_nested(self): self.cmd('mkdir a/b'); self.assertTrue((self.ws/'a/b').is_dir())
    def test_traversal(self): self.assertIn('failed',self.cmd('mkdir ../escape')); self.assertFalse((self.base/'escape').exists())
    def test_absolute(self): self.assertIn('failed',self.cmd('mkdir /tmp/escape'))
    def test_windows_drive(self): self.assertIn('failed',self.cmd('mkdir "C:/outside"'))
    def test_symlink(self):
        (self.ws/'link').symlink_to(self.base,target_is_directory=True); self.assertIn('failed',self.cmd('mkdir link/escape'))
    def test_create_read(self):
        self.assertIn('done',self.cmd('create a.txt "مرحبا"')); self.assertIn('مرحبا',self.cmd('read a.txt'))
    def test_no_overwrite(self):
        self.cmd('create a.txt one'); self.assertIn('failed',self.cmd('create a.txt two')); self.assertEqual((self.ws/'a.txt').read_text(),'one')
    def test_disallow_binary(self): self.assertIn('failed',self.cmd('create a.exe test'))
    def test_list_stat(self): self.cmd('mkdir a'); self.assertIn('a',self.cmd('list')); self.assertIn('true',self.cmd('stat a').lower())
    def test_model_write_default(self): self.assertIn('failed',t.run({'action':'mkdir','path':'a'})); self.assertFalse((self.ws/'a').exists())
    def test_model_read_default(self): self.assertIn('failed',t.run({'action':'list','path':'.'}))
    def test_model_allow(self):
        cfg=json.loads(self.cfg.read_text()); cfg.update(model_write=True,model_read=True); self.cfg.write_text(json.dumps(cfg)); self.assertIn('done',t.run({'action':'mkdir','path':'a'})); self.assertIn('done',t.run({'action':'list','path':'.'}))
    def test_url(self):
        with patch.object(t.webbrowser,'open',return_value=True) as op: self.assertIn('unverified',self.cmd('open_url https://example.com')); op.assert_called_once_with('https://example.com')
    def test_bad_url(self):
        with patch.object(t.webbrowser,'open') as op: self.assertIn('failed',self.cmd('open_url file:///tmp/x')); op.assert_not_called()
    def test_message(self): self.cmd('create chat.txt "Sent: Hello"'); self.assertIn('not proof of delivery',self.cmd('find_message chat.txt Hello'))
    def test_large(self): (self.ws/'a.txt').write_bytes(b'x'*(t.LIMIT+1)); self.assertIn('failed',self.cmd('read a.txt'))
    def test_audit(self): self.cmd('create a.txt secret'); self.assertNotIn('secret',(self.base/'mark-tools-audit.jsonl').read_text())
    def test_bridge_direct(self):
        m=types.ModuleType('plugins'); m.external_api_bridge=b
        with patch.dict(sys.modules,{'plugins':m}),patch.object(b,'run',return_value='bridge ok') as run:
            self.assertEqual(self.cmd('services'),'bridge ok'); self.assertEqual(self.cmd('weather 30 31'),'bridge ok'); self.assertEqual(run.call_count,2)

class Bridge(unittest.TestCase):
    def test_list(self):
        with patch.object(b,'config',return_value={'weather':{'enabled':True}}): self.assertIn('weather',b.run({'action':'list'})); self.assertIn('weather',b.run('{"action":"list"}'))
    def test_arg_compat(self):
        with patch.object(b,'config',return_value={'weather':{'enabled':True}}),patch.object(b,'request_service',return_value={'ok':1}) as req:
            self.assertIn('ok',b.run({'action':'call','service':'weather','arguments_json':{'latitude':30}})); self.assertEqual(req.call_args.args[1],{'latitude':30})
    def test_invalid(self): self.assertIn('failed',b.run([]))
    def test_no_redirect(self): self.assertIsNone(b.NoRedirect().redirect_request(None,None,302,'',{},'https://example.com'))
    def test_approved_fields(self):
        with self.assertRaises(b.BridgeError): b.request_service({'enabled':True,'allowed_fields':[]},{'secret':'x'})

class Installer(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); self.base=Path(self.tmp.name); app=self.base/'app'; (app/'gui').mkdir(parents=True); (app/'plugins').mkdir(); (app/'main.py').write_text(''); self.win=app/'gui/window.py'; self.old='class W:\n    def _send(self):\n        txt = "x"\n        self._log.append_log(f"You: {txt}")\n        if self.on_text_command:\n            pass\n    _log_sig = None\n'; self.win.write_text(self.old); self.bridge=app/'plugins/external_api_bridge.py'; self.bridge.write_text('# old\n'); self.cfg=self.base/'bridge-services.json'; self.cfg.write_text('{"services":{}}')
    def test_install_undo(self):
        ip.install(self.base); self.assertIn(ip.TAG,self.win.read_text()); self.assertEqual(self.cfg.read_text(),'{"services":{}}'); ip.undo(self.base); self.assertEqual(self.win.read_text(),self.old); self.assertEqual(self.bridge.read_text(),'# old\n'); self.assertFalse((self.base/'app/plugins/mark_tools.py').exists())
    def test_wrong_version(self): self.win.write_text('pass'); self.assertRaises(RuntimeError,ip.install,self.base); self.assertEqual(self.bridge.read_text(),'# old\n')
    def test_repeat(self): ip.install(self.base); self.assertRaises(RuntimeError,ip.install,self.base)
    def test_undo_modified(self): ip.install(self.base); self.win.write_text('pass'); self.assertRaises(RuntimeError,ip.undo,self.base); self.assertEqual(self.win.read_text(),'pass')

if __name__=='__main__': unittest.main(verbosity=2)
