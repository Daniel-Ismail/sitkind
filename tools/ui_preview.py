"""Render the actual Qt dashboard, with explicitly labelled demonstration data."""
import os,sys,tempfile
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
os.environ['LOCALAPPDATA']=tempfile.mkdtemp(prefix='sitkind-preview-')
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PySide6.QtWidgets import QApplication
from sitkind.ui import Window
from sitkind.core import Point
app=QApplication(sys.argv); win=Window(preview=True); win.resize(1480,1350); win.show(); app.processEvents()
win.banner.setText('DESIGN PREVIEW • Illustrative data only. No camera is running.')
win.metrics[0].setText('84%'); win.metrics[1].setText('42:18'); win.metrics[2].setText('2')
win.donut.values=[1800,342,396]; win.bars.values=list(zip(['Mon','Tue','Wed','Thu','Fri','Sat','Sun'],[72,80,77,89,85,91,84]))
win.skeleton.points={ 'nose':Point(.50,.20),'left_ear':Point(.43,.20),'right_ear':Point(.57,.20),
 'left_eye':Point(.47,.18),'right_eye':Point(.53,.18),
 'left_shoulder':Point(.32,.38),'right_shoulder':Point(.68,.38),
 'left_elbow':Point(.26,.65),'right_elbow':Point(.74,.65),
 'left_wrist':Point(.31,.87),'right_wrist':Point(.69,.87)}
win.scope.setText('Upper body only • Hips outside the camera view')
win.focus_label.setText('12:42')
for mode in ['light','dark']:
    if mode=='dark': win.toggle_theme()
    win.skeleton.repaint(); win.repaint(); app.processEvents(); win.grab().save(str(Path(__file__).resolve().parents[1]/'docs'/f'dashboard-{mode}.png'))
win.skeleton.grab().save(str(Path(__file__).resolve().parents[1]/'docs'/'pose-landmarks.png'))
win.close()
