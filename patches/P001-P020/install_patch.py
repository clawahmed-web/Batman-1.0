from pathlib import Path
import argparse, json, os, shutil, ast, hashlib, tempfile

HERE=Path(__file__).resolve().parent
TAG='MARK-P001-020'
ANCHOR='        self._log.append_log(f"You: {txt}")\n        if self.on_text_command:'
INSERT='''        self._log.append_log(f"You: {txt}")
        # MARK-P001-020: explicit typed commands, independent of model tools.
        if txt.strip().lower().split(maxsplit=1)[0] == "/mark":
            def _mark_direct():
                try:
                    from plugins.mark_tools import command
                    result = command(txt)
                except Exception as exc:
                    result = "status=failed " + str(exc)[:300]
                self._log_sig.emit("MARK: " + result)
            threading.Thread(target=_mark_direct, daemon=True).start()
            return
        if self.on_text_command:'''

def sha(data): return hashlib.sha256(data).hexdigest()

def replace(p,data):
    p.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=p.parent)
    try:
        with os.fdopen(fd,'wb') as f: f.write(data)
        os.replace(tmp,p)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def install(base):
    app=base/'app'; win=app/'gui/window.py'; plugins=app/'plugins'; backup=base/'patch-backups'/TAG
    if not (app/'main.py').is_file() or not win.is_file() or not plugins.is_dir(): raise RuntimeError('MARK layout not supported; no changes made')
    if (backup/'manifest.json').exists(): raise RuntimeError('Patch already installed; use Undo first')
    original=win.read_bytes(); source=original.decode('utf-8').replace('\r\n','\n')
    if source.count(ANCHOR)!=1 or '    def _send(self):' not in source or '_log_sig' not in source: raise RuntimeError('Unsupported GUI revision; no changes made')
    patched=source.replace(ANCHOR,INSERT,1); ast.parse(patched)
    changes={win:patched.encode('utf-8'),plugins/'mark_tools.py':(HERE/'mark_tools.py').read_bytes(),plugins/'external_api_bridge.py':(HERE/'external_api_bridge.py').read_bytes()}
    for p,data in changes.items(): ast.parse(data.decode('utf-8'))
    cfg=base/'mark-tools-policy.json'
    if not cfg.exists(): changes[cfg]=json.dumps({'workspace':str(base/'Workspace'),'model_write':False,'model_read':False,'direct_open_url':True},indent=2).encode()
    bridge=base/'bridge-services.json'
    if not bridge.exists(): changes[bridge]=(HERE/'bridge-services.example.json').read_bytes()
    backup.mkdir(parents=True,exist_ok=True)
    manifest=[]
    for i,(p,data) in enumerate(changes.items()):
        old=p.read_bytes() if p.exists() else None
        if old is not None: replace(backup/str(i),old)
        manifest.append({'path':str(p.relative_to(base)),'before':str(i) if old is not None else None,'after':sha(data)})
    replace(backup/'manifest.json',json.dumps(manifest,indent=2).encode())
    applied=[]
    try:
        (base/'Workspace').mkdir(exist_ok=True)
        for p,data in changes.items(): replace(p,data); applied.append(p)
    except Exception:
        for p in reversed(applied):
            m=next(m for m in manifest if m['path']==str(p.relative_to(base)))
            if m['before'] is None: p.unlink(missing_ok=True)
            else: replace(p,(backup/m['before']).read_bytes())
        (backup/'manifest.json').unlink(); raise
    print('Installed. Restart MARK. Type /mark help in COMMAND.')

def undo(base):
    backup=base/'patch-backups'/TAG; mp=backup/'manifest.json'
    manifest=json.loads(mp.read_text())
    # Do not clobber later updates or user-edited configs. Newly-created configs stay.
    for m in manifest:
        p=base/m['path']
        if p.suffix=='.json': continue
        if not p.exists() or sha(p.read_bytes())!=m['after']: raise RuntimeError('File changed since install; refusing rollback: '+m['path'])
    for m in manifest:
        p=base/m['path']
        if p.suffix=='.json': continue
        if m['before'] is None: p.unlink()
        else: replace(p,(backup/m['before']).read_bytes())
    mp.unlink(); print('Code restored. User configuration and Workspace retained.')

if __name__=='__main__':
    a=argparse.ArgumentParser(); a.add_argument('--undo',action='store_true'); a.add_argument('--base',type=Path,default=Path(os.environ.get('LOCALAPPDATA','.') )/'Mark-LVIII'); ns=a.parse_args()
    (undo if ns.undo else install)(ns.base)
