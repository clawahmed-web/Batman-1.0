"""Local custom centrepiece for MARK LVIII. No network or AI tools."""
import json, math, shutil, uuid, time
from pathlib import Path
from PyQt6.QtCore import Qt, QRectF, QPointF, QUrl
from PyQt6.QtGui import QPixmap, QMovie, QColor, QPen, QPolygonF, QImageReader
from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFileDialog, QComboBox, QMessageBox, QCheckBox, QSlider)

ROOT = Path(__file__).resolve().parent.parent / 'config' / 'custom_avatars'
CFG = ROOT / 'settings.json'
EXT = {'.png','.jpg','.jpeg','.webp','.gif','.mp4','.webm','.obj','.glb','.gltf'}
STATES = ('DEFAULT','LISTENING','THINKING','SPEAKING','SLEEPING')

def load():
    try:
        d=json.loads(CFG.read_text(encoding='utf-8'))
        return d if isinstance(d,dict) else {}
    except (OSError, ValueError): return {}

def save(d):
    ROOT.mkdir(parents=True,exist_ok=True)
    tmp=CFG.with_suffix('.tmp'); tmp.write_text(json.dumps(d,indent=2),encoding='utf-8'); tmp.replace(CFG)

def asset(name):
    if not isinstance(name,str) or Path(name).name != name: return None
    p=ROOT/name
    return p if p.is_file() and p.suffix.lower() in EXT else None

class Centre:
    def __init__(self,hud):
        self.hud=hud; self.cfg=load(); self.path=None; self.pix=None; self.movie=None
        self.player=None; self.sink=None; self.mesh=None; self.error=''
    def close_media(self):
        if self.movie: self.movie.stop(); self.movie.deleteLater()
        if self.player: self.player.stop(); self.player.deleteLater()
        if self.sink: self.sink.deleteLater()
        self.movie=self.player=self.sink=self.pix=self.mesh=None
    def refresh(self):
        self.cfg=load(); self.close_media(); self.path=None; self.hud.update()
    def switch(self,path):
        self.close_media(); self.path=path; self.error=''
        if not path: return
        try:
            ext=path.suffix.lower()
            if ext=='.gif':
                self.movie=QMovie(str(path)); self.movie.frameChanged.connect(lambda _: self.hud.update()); self.movie.start()
            elif ext in ('.mp4','.webm'):
                from PyQt6.QtMultimedia import QMediaPlayer,QVideoSink
                self.player=QMediaPlayer(self.hud); self.sink=QVideoSink(self.hud)
                self.sink.videoFrameChanged.connect(self.frame); self.player.setVideoSink(self.sink)
                self.player.setLoops(-1); self.player.errorOccurred.connect(lambda *a: setattr(self,'error','Video playback failed: '+self.player.errorString()) if self.player else None)
                self.player.setSource(QUrl.fromLocalFile(str(path))); self.player.play()
            elif ext in ('.obj','.glb','.gltf'):
                import trimesh, numpy as np
                obj=trimesh.load(str(path),force='scene',process=False)
                mesh=obj.to_geometry() if hasattr(obj,'to_geometry') else obj.dump(concatenate=True)
                v=np.asarray(mesh.vertices,dtype=float); f=np.asarray(mesh.faces,dtype=int)
                if not len(v) or not len(f): raise ValueError('Empty mesh')
                if len(f)>2500: raise ValueError('Mesh exceeds 2,500 triangles; decimate in Blender first')
                v=v-(v.min(0)+v.max(0))/2; v=v/max(float(abs(v).max()),1e-9)
                self.mesh=(v,f)
            else:
                self.pix=QPixmap(str(path))
                if self.pix.isNull(): raise ValueError('Unsupported or corrupt image')
        except Exception as e: self.error=str(e)
    def frame(self,frame):
        image=frame.toImage()
        if not image.isNull(): self.pix=QPixmap.fromImage(image); self.hud.update()
    def paint(self,p,cx,top,w,h):
        if not self.cfg.get('enabled'):
            if self.path: self.close_media(); self.path=None
            return False
        state=str(getattr(self.hud,'state','')).upper()
        if state=='PROCESSING': state='THINKING'
        slots=self.cfg.get('slots',{})
        path=asset(slots.get(state)) or asset(slots.get('DEFAULT'))
        if path!=self.path: self.switch(path)
        if not path or self.error: return False
        factor=float(self.cfg.get('scale',85))/100
        amp=min(1,max(0,float(getattr(self.hud,'_amp_disp',0) or 0)))
        if self.cfg.get('reactive',True) and state=='SPEAKING': factor*=1+0.035*amp
        size=min(w,h)*factor; cy=top+h/2
        if self.mesh is not None:
            import numpy as np
            v,f=self.mesh; angle=time.monotonic()*0.38 if self.cfg.get('reactive',True) else 0
            c,s=math.cos(angle),math.sin(angle); rot=np.array([[c,0,s],[0,1,0],[-s,0,c]])
            vv=v@rot.T; xy=vv[:,:2]*size*.46; tri=vv[f]; order=np.argsort(tri[:,:,2].mean(1))
            p.save(); p.setPen(Qt.PenStyle.NoPen)
            normals=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]); shades=np.abs(normals[:,2])/np.maximum(np.linalg.norm(normals,axis=1),1e-9)
            for i in order:
                shade=float(shades[i])
                p.setBrush(QColor(int(30+55*shade),int(85+120*shade),int(115+135*shade)))
                p.drawPolygon(QPolygonF([QPointF(cx+float(xy[j,0]),cy-float(xy[j,1])) for j in f[i]]))
            p.restore(); return True
        pix=self.movie.currentPixmap() if self.movie else self.pix
        if pix is None or pix.isNull(): return False
        ratio=min(size/pix.width(),size/pix.height()); ww,hh=pix.width()*ratio,pix.height()*ratio
        p.save(); p.setRenderHint(p.RenderHint.SmoothPixmapTransform); p.drawPixmap(QRectF(cx-ww/2,cy-hh/2,ww,hh),pix,QRectF(pix.rect())); p.restore(); return True

def paint_custom(hud,p,cx,top,w,h):
    try:
        if not hasattr(hud,'_custom_centre'): hud._custom_centre=Centre(hud)
        return hud._custom_centre.paint(p,cx,top,w,h)
    except Exception: return False

def manager(window):
    hud=window.hud
    if not hasattr(hud,'_custom_centre'): hud._custom_centre=Centre(hud)
    d=load(); slots=dict(d.get('slots',{})); dialog=QDialog(window); dialog.setWindowTitle('MARK LVIII | Avatar Manager'); dialog.resize(570,390)
    lay=QVBoxLayout(dialog); lay.addWidget(QLabel('Custom avatar • assign a separate file for each assistant state'))
    enabled=QCheckBox('Use custom avatar instead of built-in centre'); enabled.setChecked(bool(d.get('enabled'))); lay.addWidget(enabled)
    labels={}
    for state in STATES:
        row=QHBoxLayout(); row.addWidget(QLabel(state)); label=QLabel(slots.get(state,'Default fallback')); labels[state]=label; row.addWidget(label,1)
        choose=QPushButton('Import'); clear=QPushButton('Clear')
        def pick(checked=False,state=state):
            file,_=QFileDialog.getOpenFileName(dialog,'Import avatar','','Avatar (*.png *.jpg *.jpeg *.webp *.gif *.mp4 *.webm *.obj *.glb)')
            if not file: return
            src=Path(file); ext=src.suffix.lower()
            try:
                if ext not in EXT or src.stat().st_size>150*1024**2: raise ValueError('Unsupported file or over 150 MB')
                if ext in {'.png','.jpg','.jpeg','.webp','.gif'} and not QImageReader(str(src)).canRead(): raise ValueError('Invalid image')
                if ext in {'.obj','.glb','.gltf'}:
                    import trimesh
                    if ext=='.gltf': raise ValueError('Export as self-contained GLB instead (external files are not copied).')
                ROOT.mkdir(parents=True,exist_ok=True); name=uuid.uuid4().hex+ext; shutil.copy2(src,ROOT/name); slots[state]=name; labels[state].setText(src.name); enabled.setChecked(True)
            except Exception as e: QMessageBox.warning(dialog,'Import failed',str(e))
        def remove(checked=False,state=state): slots.pop(state,None); labels[state].setText('Default fallback')
        choose.clicked.connect(pick); clear.clicked.connect(remove); row.addWidget(choose); row.addWidget(clear); lay.addLayout(row)
    reactive=QCheckBox('Reactive motion / 3D rotation'); reactive.setChecked(d.get('reactive',True)); lay.addWidget(reactive)
    lay.addWidget(QLabel('Avatar size')); size=QSlider(Qt.Orientation.Horizontal); size.setRange(25,100); size.setValue(int(d.get('scale',85))); lay.addWidget(size)
    lay.addWidget(QLabel('PNG/GIF/video; OBJ/GLB static geometry only. No rig or lip-sync.'))
    if hud._custom_centre.error: lay.addWidget(QLabel('Playback error: '+hud._custom_centre.error))
    buttons=QHBoxLayout(); apply=QPushButton('Save & Apply'); cancel=QPushButton('Cancel'); buttons.addWidget(apply); buttons.addWidget(cancel); lay.addLayout(buttons)
    def commit():
        if enabled.isChecked() and not asset(slots.get('DEFAULT')): QMessageBox.warning(dialog,'Default required','Import a DEFAULT avatar first.'); return
        try:
            save({'enabled':enabled.isChecked(),'slots':slots,'reactive':reactive.isChecked(),'scale':size.value()}); hud._custom_centre.refresh(); dialog.accept()
        except Exception as e: QMessageBox.warning(dialog,'Save failed',str(e))
    apply.clicked.connect(commit); cancel.clicked.connect(dialog.reject); dialog.exec()

def add_button(window,overlay):
    b=QPushButton('AVATAR MANAGER'); b.setMinimumHeight(32); b.clicked.connect(lambda: manager(window)); overlay.layout().insertWidget(2,b)
