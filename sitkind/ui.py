import sys, time, asyncio, ctypes, math
from pathlib import Path
from dataclasses import asdict
from PySide6.QtCore import Qt,QTimer,QRectF,QPointF,QSize
from PySide6.QtGui import QPainter,QColor,QPen,QFont,QIcon,QPixmap,QDesktopServices
from PySide6.QtWidgets import (QApplication,QMainWindow,QWidget,QLabel,QPushButton,QHBoxLayout,QVBoxLayout,
 QGridLayout,QFrame,QProgressBar,QSpinBox,QDoubleSpinBox,QCheckBox,QComboBox,QMessageBox,QSystemTrayIcon,
 QMenu,QStyle,QDialog,QGraphicsDropShadowEffect)
from .core import Settings,FocusTimer,Result,Observation
from .storage import Store

BRANDING = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parents[1])) / 'assets' / 'branding'
COLORS={'good':'#6D4FE0','adjust':'#e69a58','other':'#d8d3e5'}

class Chart(QWidget):
    def __init__(self,kind):
        super().__init__(); self.kind=kind; self.values=[]; self.dark=False
        self.setMinimumHeight(105)
        self.setAccessibleName('Posture time distribution' if kind=='donut' else 'Daily within-range percentage')
    def paintEvent(self,event):
        p=QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        text=QColor('#e8e6ef' if self.dark else '#252333')
        muted=QColor('#aaa7bc' if self.dark else '#767286')
        p.setFont(QFont('Segoe UI',10))
        if self.kind=='donut':
            vals=self.values or [0,0,0]; total=sum(vals)
            side=min(self.height()-22,116); r=QRectF(22,15,side,side)
            p.setPen(QPen(QColor('#dedbe6' if not self.dark else '#343043'),18)); p.drawEllipse(r.adjusted(12,12,-12,-12))
            start=90*16
            for value,color in zip(vals,COLORS.values()):
                span=int(-360*16*value/total) if total else 0
                p.setPen(QPen(QColor(color),18)); p.drawArc(r.adjusted(12,12,-12,-12),start,span); start+=span
            classified=vals[0]+vals[1]
            score=f'{round(100*vals[0]/classified)}%' if classified else '—'
            p.setPen(text); p.setFont(QFont('Segoe UI',20,QFont.Weight.DemiBold)); p.drawText(r,Qt.AlignmentFlag.AlignCenter,score)
            p.setFont(QFont('Segoe UI',10))
            for i,(label,value,color) in enumerate(zip(['Within range','Adjust','Unassessed / moving'],vals,COLORS.values())):
                y=28+i*30; p.setBrush(QColor(color)); p.setPen(Qt.PenStyle.NoPen); p.drawEllipse(QPointF(side+48,y-4),4,4)
                p.setPen(text); p.drawText(side+62,y,label)
                p.setPen(muted); p.drawText(side+62,y+15,f'{value/60:.1f} min')
        else:
            values=self.values or [(x,None) for x in ['Mon','Tue','Wed','Thu','Fri','Sat','Sun']]
            w=(self.width()-46)/7; top=26; bottom=self.height()-32
            p.setPen(QPen(QColor('#363244' if self.dark else '#ebe8f1'),1))
            for value in [0,50,100]:
                y=bottom-(bottom-top)*value/100; p.drawLine(QPointF(30,y),QPointF(self.width()-8,y))
                p.setPen(muted); p.drawText(0,int(y+4),str(value)); p.setPen(QColor('#363244' if self.dark else '#ebe8f1'))
            for i,(day,value) in enumerate(values):
                x=40+i*w; h=(bottom-top)*(value or 0)/100
                p.setPen(Qt.PenStyle.NoPen); p.setBrush(QColor(('#9E8CF5' if i<6 else '#9E8CF5') if self.dark else ('#9E8CF5' if i<6 else '#6D4FE0')))
                if value is not None: p.drawRoundedRect(QRectF(x,bottom-h,w*.52,max(2,h)),5,5)
                p.setPen(text); p.drawText(QRectF(x-8,2,w,20),Qt.AlignmentFlag.AlignCenter,'—' if value is None else str(round(value)))
                p.setPen(muted); p.drawText(QRectF(x-8,bottom+8,w,20),Qt.AlignmentFlag.AlignCenter,day)
        p.end()

class Skeleton(QWidget):
    EDGES = [('left_ear','left_eye'),('left_eye','nose'),('nose','right_eye'),
             ('right_eye','right_ear'),('left_shoulder','right_shoulder'),
             ('left_shoulder','left_elbow'),('left_elbow','left_wrist'),
             ('right_shoulder','right_elbow'),('right_elbow','right_wrist'),
             ('left_shoulder','left_hip'),('right_shoulder','right_hip'),
             ('left_hip','right_hip'),('left_hip','left_knee'),
             ('left_knee','left_ankle'),('right_hip','right_knee'),
             ('right_knee','right_ankle')]

    def __init__(self):
        super().__init__(); self.points={}; self.setMinimumSize(250,115)
        self.setAccessibleName('Private pose landmarks. Only confident visible joints are shown.')

    def paintEvent(self,event):
        p=QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        bounds=QRectF(self.rect()).adjusted(1,1,-1,-1)
        p.setPen(QPen(QColor('#302943'),1)); p.setBrush(QColor('#15131C'))
        p.drawRoundedRect(bounds,14,14)
        p.setPen(QColor('#302A40'))
        for x in range(18,self.width()-12,22):
            for y in range(44,self.height()-26,22): p.drawPoint(x,y)
        p.setFont(QFont('Segoe UI',8))
        p.setPen(QColor('#B3A8D1')); p.drawText(14,23,'POSE LANDMARKS')
        valid={k:v for k,v in self.points.items() if v.confidence>=.65
               and math.isfinite(v.x) and math.isfinite(v.y)
               and 0<=v.x<=1 and 0<=v.y<=1}
        # Preserve camera-normalized positions; never fill in occluded joints.
        area=QRectF(24,38,self.width()-48,self.height()-70)
        def point(name):
            q=valid[name]
            return QPointF(area.left()+(1-q.x)*area.width(),area.top()+q.y*area.height())
        segments=[(point(a),point(b)) for a,b in self.EDGES if a in valid and b in valid]
        # A structural connector between two observed pairs, not an extra detected joint.
        if all(n in valid for n in ('left_ear','right_ear','left_shoulder','right_shoulder')):
            segments.append(((point('left_ear')+point('right_ear'))/2,
                             (point('left_shoulder')+point('right_shoulder'))/2))
        for width,color in [(7,'#29203F'),(2,'#9E8CF5')]:
            pen=QPen(QColor(color),width); pen.setCapStyle(Qt.PenCapStyle.RoundCap); p.setPen(pen)
            for a,b in segments: p.drawLine(a,b)
        for name in valid:
            pos=point(name)
            p.setPen(Qt.PenStyle.NoPen); p.setBrush(QColor(109,79,224,45)); p.drawEllipse(pos,9,9)
            p.setPen(QPen(QColor('#9E8CF5'),1.3)); p.setBrush(QColor('#6D4FE0')); p.drawEllipse(pos,4.5,4.5)
            p.setPen(Qt.PenStyle.NoPen); p.setBrush(QColor('#F7F5F0')); p.drawEllipse(pos,1.8,1.8)
        p.setPen(QColor('#A69DB8')); p.setFont(QFont('Segoe UI',8))
        p.drawText(14,self.height()-13,f'{len(valid):02d} visible points' if valid else 'Waiting for landmarks')
        p.drawText(QRectF(0,self.height()-27,self.width()-14,20),Qt.AlignmentFlag.AlignRight,'LOCAL · PRIVATE')
        if not valid:
            p.setPen(QColor('#D6CFE5')); p.drawText(area,Qt.AlignmentFlag.AlignCenter,'Start a session to see your pose')
        p.end()

class Window(QMainWindow):
    def __init__(self,preview=False):
        super().__init__(); self.preview=preview; self.settings=Settings(); self.store=Store()
        self.worker=None; self.starting=False; self.dark=False; self.last_obs=None; self.last_tick=None
        self.counts=[0.,0.,0.]; self.session_seconds=0.; self.alerts=0; self.focus=FocusTimer(self.settings)
        self.last_result=Result('paused','Camera is off'); self.focus_enabled=True; self.tasks=set(); self.stopping=False
        self.setWindowTitle('SitKind'); self.setMinimumSize(820,640)
        screen=self.screen().availableGeometry()
        height=min(760,max(640,int(screen.height()*.72)))
        width=min(1100,max(820,int(screen.width()*screen.height()*.52/height)))
        self.resize(width,height)
        self.move(screen.center()-self.rect().center())
        root=QWidget(); self.setCentralWidget(root); outer=QVBoxLayout(root); outer.setContentsMargins(0,0,0,0); outer.setSpacing(0)
        body=QWidget(); outer.addWidget(body); bl=QVBoxLayout(body); bl.setContentsMargins(18,12,18,10); bl.setSpacing(7)
        nav=QHBoxLayout(); self.brand=QLabel(); self.brand.setObjectName('brand'); self.brand.setFixedSize(125,38); self.brand.setAccessibleName('SitKind'); nav.addWidget(self.brand); nav.addStretch()
        overview=QPushButton('Overview'); overview.setObjectName('pillactive'); overview.clicked.connect(self.showNormal); nav.addWidget(overview)
        focus_nav=QPushButton('Focus'); nav.addWidget(focus_nav)
        settings_nav=QPushButton('Preferences'); nav.addWidget(settings_nav)
        self.theme=QPushButton('Dark mode'); self.theme.clicked.connect(self.toggle_theme); nav.addWidget(self.theme)
        private=QLabel('  ●  On-device only'); private.setObjectName('privacy'); nav.addWidget(private); bl.addLayout(nav)
        top=QHBoxLayout(); title=QVBoxLayout()
        self.heading=QLabel('Small changes. Better habits.'); self.heading.setObjectName('heading'); title.addWidget(self.heading)
        top.addLayout(title); top.addStretch()
        self.start=QPushButton('Start session  +'); self.start.setObjectName('primary'); self.start.clicked.connect(self.start_clicked); top.addWidget(self.start); bl.addLayout(top)
        rule=QFrame(); rule.setObjectName('rule'); rule.setFixedHeight(1); bl.addWidget(rule)
        self.banner=QLabel('Ready when you are. Begin with your personal calibration.'); self.banner.setObjectName('banner'); self.banner.setWordWrap(True); bl.addWidget(self.banner)
        stats=QHBoxLayout(); stats.setSpacing(10); self.metrics=[]
        for label,value,note in [('Within-range score','—','Of assessed time'),('Session duration','00:00','Time in this session'),('Gentle reminders','0','A nudge when it matters')]:
            card,cl=self.card(label); card.setObjectName('statcard'); big=QLabel(value); big.setObjectName('metric'); cl.addWidget(big)
            big.setToolTip(note); self.metrics.append(big); stats.addWidget(card)
        bl.addLayout(stats)
        middle=QHBoxLayout(); middle.setSpacing(10)
        card,cl=self.card('Your posture this week'); self.bars=Chart('bar'); self.bars.setMinimumHeight(105); self.bars.values=self.store.week(); cl.addWidget(self.bars)
        caption=QLabel('Daily time within your calibrated range  ·  %'); caption.setObjectName('muted'); cl.addWidget(caption); middle.addWidget(card,6)
        card,cl=self.card('Session balance'); self.donut=Chart('donut'); self.donut.setMinimumHeight(105); cl.addWidget(self.donut)
        caption=QLabel('Movement and unassessed time stay separate.'); caption.setObjectName('muted'); cl.addWidget(caption); middle.addWidget(card,5); bl.addLayout(middle)
        lower=QHBoxLayout(); lower.setSpacing(10)
        live,cl=self.card('Live posture'); self.skeleton=Skeleton(); self.skeleton.setMinimumHeight(115); cl.addWidget(self.skeleton)
        self.scope=QLabel('Upper body only until hips are visible and calibrated'); self.scope.setWordWrap(True); cl.addWidget(self.scope); lower.addWidget(live,5)
        focus_card,cl=self.card('Time to look away'); self.focus_label=QLabel('20:00'); self.focus_label.setObjectName('metric'); cl.addWidget(self.focus_label)
        text=QLabel('Look about 6 metres away for 20 seconds. A small pause for your eyes.'); text.setWordWrap(True); cl.addWidget(text)
        self.break_button=QPushButton('Take an eye break'); self.break_button.setObjectName('accent'); self.break_button.clicked.connect(self.take_break); cl.addWidget(self.break_button)
        self.focus_check=QCheckBox('Focus reminders'); self.focus_check.setChecked(True); self.focus_check.toggled.connect(lambda v:setattr(self,'focus_enabled',v)); cl.addWidget(self.focus_check); cl.addStretch(); lower.addWidget(focus_card,4); bl.addLayout(lower)
        self.preferences=QDialog(self); self.preferences.setWindowTitle('SitKind Preferences'); self.preferences.resize(700,280)
        settings_card,cl=self.card('Preferences'); pref_layout=QVBoxLayout(self.preferences); pref_layout.addWidget(settings_card); self.inputs=[]
        basic=QGridLayout(); basic.setHorizontalSpacing(24)
        def spin(layout,label,value,lo,hi,col,suffix=''):
            box=QSpinBox(); box.setRange(lo,hi); box.setValue(value); box.setSuffix(suffix); box.setAccessibleName(label)
            layout.addWidget(QLabel(label),0,col); layout.addWidget(box,1,col); self.inputs.append(box); return box
        self.interval=spin(basic,'Eye break every',20,1,120,0,' min')
        self.cooldown=spin(basic,'Time between reminders',120,30,900,1,' sec')
        self.sound=QCheckBox('Play a gentle sound'); self.sound.setChecked(True); basic.addWidget(self.sound,1,2); self.inputs.append(self.sound)
        cl.addLayout(basic)
        row=QHBoxLayout()
        self.advanced_toggle=QPushButton('Advanced settings  +'); self.advanced_toggle.setCheckable(True); row.addWidget(self.advanced_toggle); row.addStretch()
        recal=QPushButton('Recalibrate posture'); recal.clicked.connect(self.recalibrate); row.addWidget(recal); cl.addLayout(row)
        self.advanced=QWidget(); advanced_layout=QVBoxLayout(self.advanced); advanced_layout.setContentsMargins(0,8,0,0)
        controls=QGridLayout(); controls.setHorizontalSpacing(18)
        self.camera=spin(controls,'Camera index',0,0,8,0)
        self.hold=spin(controls,'Wait before posture reminder',12,5,60,1,' sec')
        self.cm=spin(controls,'Calibration distance',60,30,150,2,' cm')
        self.model=QComboBox(); self.model.addItems(['full','lite','heavy']); self.model.setAccessibleName('Pose model'); self.inputs.append(self.model)
        controls.addWidget(QLabel('Pose model'),0,3); controls.addWidget(self.model,1,3); advanced_layout.addLayout(controls)
        actions=QHBoxLayout(); self.eyes=QCheckBox('Use eye and distance estimates'); self.eyes.setChecked(True); self.inputs.append(self.eyes); actions.addWidget(self.eyes); actions.addStretch()
        permissions=QPushButton('Camera permissions'); permissions.clicked.connect(self.open_permissions); actions.addWidget(permissions)
        delete=QPushButton('Clear history'); delete.clicked.connect(self.clear_history); actions.addWidget(delete)
        advanced_layout.addLayout(actions); self.advanced.hide(); cl.addWidget(self.advanced)
        self.advanced_toggle.toggled.connect(self.advanced.setVisible)
        self.advanced_toggle.toggled.connect(lambda checked:self.advanced_toggle.setText('Advanced settings  −' if checked else 'Advanced settings  +'))
        cl.addWidget(QLabel('Changes apply to your next session.'))
        focus_nav.clicked.connect(self.break_button.setFocus)
        settings_nav.clicked.connect(self.preferences.show)
        self.progress=QProgressBar(); self.progress.setRange(0,100); self.progress.hide(); bl.addWidget(self.progress)
        footer=QLabel('Private by design. No video saved or uploaded.  •  Personal awareness, not a medical assessment.'); footer.setObjectName('muted'); footer.setWordWrap(True); bl.addWidget(footer)
        icon=QIcon(str(BRANDING/'windows'/'sitkind.ico')); self.setWindowIcon(icon)
        self.tray=QSystemTrayIcon(icon,self)
        menu=QMenu(); menu.addAction('Show dashboard',self.showNormal); menu.addAction('Stop camera',self.stop_monitor); menu.addAction('Quit',self.close); self.tray.setContextMenu(menu); self.tray.setToolTip('SitKind • camera off'); self.tray.show()
        self.tray.activated.connect(lambda reason:self.showNormal())
        self.timer=QTimer(self); self.timer.timeout.connect(self.poll); self.timer.start(200)
        self.save_timer=QTimer(self); self.save_timer.timeout.connect(self.save_history); self.save_timer.start(30000)
        self.apply_theme()
        if sys.platform=='win32':
            from ctypes import wintypes
            ctypes.windll.wtsapi32.WTSRegisterSessionNotification.argtypes=[wintypes.HWND,wintypes.DWORD]
            ctypes.windll.wtsapi32.WTSUnRegisterSessionNotification.argtypes=[wintypes.HWND]
            ctypes.windll.wtsapi32.WTSRegisterSessionNotification(int(self.winId()),0)

    def card(self,title):
        w=QFrame(); w.setObjectName('card'); l=QVBoxLayout(w); l.setContentsMargins(12,8,12,8); l.setSpacing(5)
        t=QLabel(title); t.setObjectName('cardtitle'); l.addWidget(t)
        shadow=QGraphicsDropShadowEffect(w); shadow.setBlurRadius(10); shadow.setOffset(0,2); shadow.setColor(QColor(25,20,45,7)); w.setGraphicsEffect(shadow)
        return w,l
    def apply_theme(self):
        logo='sitkind-logo-dark-2000w.png' if self.dark else 'sitkind-logo-2000w.png'
        self.brand.setPixmap(QPixmap(str(BRANDING/'png'/logo)).scaled(125,38,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation))
        bg,card,fg,muted,border=('#141414','#242327','#F7F5F0','#b7b2be','#3b383f') if self.dark else ('#F7F5F0','#faf9f6','#141414','#716e72','#dedbd5')
        sheen_top='#38333F' if self.dark else '#FFFFFF'
        sheen_mid='#2B2830' if self.dark else '#FCFAFF'
        self.setStyleSheet(f'''QWidget {{font-family: "Segoe UI Variable", "Segoe UI", "DejaVu Sans"; font-size:12px; color:{fg}; background:{bg};}}
        QFrame#card,QFrame#statcard {{background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 {sheen_top},stop:0.18 {sheen_mid},stop:1 {card});border:1px solid {border};border-top:1px solid {sheen_top};border-radius:14px;}}
         QFrame#card QLabel,QFrame#statcard QLabel {{background:transparent;}}
        QLabel#brand {{font-size:22px;font-weight:700;}} QLabel#heading {{font-size:24px;font-weight:700;}}
        QLabel#metric {{font-size:29px;font-weight:600;}} QLabel#eyebrow {{font-size:11px;letter-spacing:2px;color:{muted};}}
        QLabel#muted {{color:{muted};font-size:12px;}} QLabel#cardtitle {{font-size:14px;font-weight:600;}}
        QLabel#privacy {{color:{muted};font-size:12px;}} QFrame#rule {{background:{border};}}
        QLabel#banner {{background:{'#362c40' if self.dark else '#EAE5FB'};border-radius:10px;padding:8px 12px;color:{'#C7BAFF' if self.dark else '#6D4FE0'};}}
        QPushButton {{background:{card};border:1px solid {border};border-radius:12px;padding:7px 12px;}}
        QPushButton:hover {{border:1px solid #6D4FE0;}} QPushButton#pillactive {{background:{'#444049' if self.dark else '#ffffff'};font-weight:600;}}
        QPushButton#primary {{background:{'#9E8CF5' if self.dark else '#141414'};color:{'#141414' if self.dark else '#ffffff'};border:0;border-radius:14px;padding:10px 18px;font-weight:600;}}
        QPushButton#accent {{background:#6D4FE0;color:#fff;border:0;}} QPushButton:disabled {{color:{muted};}}
        QSpinBox,QComboBox {{background:{card};border:1px solid {border};border-radius:8px;padding:8px;}}
        QProgressBar {{border:0;background:{border};height:9px;}} QProgressBar::chunk {{background:#6D4FE0;border-radius:4px;}}
        QCheckBox {{background:transparent;}} ''')
        self.donut.dark=self.dark; self.bars.dark=self.dark; self.donut.update(); self.bars.update()
    def toggle_theme(self):
        self.dark=not self.dark; self.theme.setText('Light mode' if self.dark else 'Dark mode'); self.apply_theme()
    def start_clicked(self):
        if self.worker:
            self.stop_monitor(); return
        if self.starting: return
        task=asyncio.create_task(self.start_monitor()); self.tasks.add(task); task.add_done_callback(self.tasks.discard)
    async def start_monitor(self):
        if self.preview:
            QMessageBox.information(self,'UI preview','Run on Windows with the packaged models to use a webcam.'); return
        answer=QMessageBox.question(self,'Allow local camera processing?',
            'SitKind uses your webcam while this session is running, including when minimized. '
            'Frames and landmarks are never saved or uploaded. Only daily time totals are saved. '
            'Stop or close the app to release the camera. Continue?',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)
        if answer!=QMessageBox.StandardButton.Yes: return
        self.starting=True; self.start.setEnabled(False)
        try:
            from .permissions import request_camera
            await request_camera()
            if self.stopping: return
            from .capture import Monitor
            self.settings=Settings(camera=self.camera.value(),model=self.model.currentText(),cooldown_seconds=self.cooldown.value(),
                focus_minutes=self.interval.value(),sustain_seconds=self.hold.value(),baseline_cm=self.cm.value(),chime=self.sound.isChecked(),face_enabled=self.eyes.isChecked())
            self.focus=FocusTimer(self.settings); self.counts=[0.,0.,0.]; self.session_seconds=0.; self.alerts=0
            self.last_tick=None; self.last_obs=None; self.worker=Monitor(self.settings)
            self.worker.failed.connect(self.failure); self.worker.finished.connect(self.stopped); self.worker.start()
            for w in self.inputs: w.setEnabled(False)
            self.start.setText('Stop session'); self.banner.setText('Starting local inference…'); self.tray.setToolTip('SitKind • camera active')
        except Exception as exc: self.failure(str(exc))
        finally: self.starting=False; self.start.setEnabled(True)
    def stop_monitor(self):
        if self.worker:
            self.worker.stop(); self.start.setEnabled(False); self.banner.setText('Releasing camera…')
    def stopped(self):
        if self.worker and self.worker.camera and self.worker.camera.is_alive():
            self.start.setEnabled(False); self.banner.setText('Camera driver stalled. Exit the app before restarting.'); return
        if self.worker: self.worker.deleteLater()
        self.worker=None; self.start.setText('Start session  +'); self.start.setEnabled(True); self.last_tick=None
        self.skeleton.points={}; self.skeleton.update(); self.progress.hide(); self.tray.setToolTip('SitKind • camera off')
        for w in self.inputs: w.setEnabled(True)
        self.banner.setText('Session stopped. Camera is off.'); self.save_history()
    def failure(self,message):
        self.banner.setText('Monitoring unavailable. Check camera access or choose another camera in Preferences.')
        box=QMessageBox(self); box.setWindowTitle('Monitoring unavailable'); box.setText(message)
        button=box.addButton('Camera settings',QMessageBox.ButtonRole.ActionRole); box.addButton(QMessageBox.StandardButton.Ok)
        box.exec()
        if box.clickedButton()==button: self.open_permissions()
    def recalibrate(self):
        if self.worker: self.worker.calibrate_event.set(); self.banner.setText('Starting a fresh personal calibration.')
    def take_break(self):
        if self.worker:
            self.focus.start_break(time.monotonic()); self.banner.setText('Look into the distance for 20 seconds. Relax your shoulders.')
    def notify(self,title,detail):
        self.alerts+=1; self.tray.showMessage(title,detail,QSystemTrayIcon.MessageIcon.Information,5000)
        if self.settings.chime:
            if sys.platform=='win32':
                import winsound
                winsound.MessageBeep(winsound.MB_OK)
            else: QApplication.beep()
    def poll(self):
        if not self.worker: return
        packet=self.worker.poll()
        if packet is None:
            if self.last_tick and time.monotonic()-self.last_tick>2:
                self.banner.setText('Waiting for fresh observations; no posture score is being added.')
                self.skeleton.points={}; self.skeleton.update()
            return
        result,obs,_cpu=packet; now=time.monotonic()
        dt=0 if self.last_tick is None else now-self.last_tick; self.last_tick=now
        if 0<dt<1.5:
            self.session_seconds+=dt
            idx=0 if result.state=='good' else 1 if result.state=='adjust' else 2
            self.counts[idx]+=dt; self.store.add(result.state,dt)
        self.last_result=result; self.last_obs=obs
        self.banner.setText(result.detail); self.scope.setText(result.scope)
        self.skeleton.points=obs.points
        if not self.isMinimized(): self.skeleton.update()
        self.progress.setVisible(result.state=='calibrating'); self.progress.setValue(result.progress)
        if result.reminder: self.notify('A small posture check','Your position has changed for a while. Find a comfortable position or move.')
        if self.focus.update(now,bool(obs.points),self.focus_enabled): self.notify('Time to look away','Look about 6 metres away for 20 seconds, and change position.')
        remaining=max(0,self.settings.focus_minutes*60-self.focus.elapsed)
        if self.focus.break_until is not None: remaining=max(0,self.focus.break_until-now)
        self.focus_label.setText(f'{int(remaining)//60:02d}:{int(remaining)%60:02d}'+('  break' if self.focus.break_until else ''))
        total=self.counts[0]+self.counts[1]
        self.metrics[0].setText(f'{100*self.counts[0]/total:.0f}%' if total else '—')
        self.metrics[1].setText(f'{int(self.session_seconds)//60:02d}:{int(self.session_seconds)%60:02d}')
        self.metrics[2].setText(str(self.alerts))
        self.donut.values=self.counts; self.bars.values=self.store.week()
        if not self.isMinimized(): self.donut.update(); self.bars.update()
    def open_permissions(self):
        from PySide6.QtCore import QUrl
        QDesktopServices.openUrl(QUrl('ms-settings:privacy-webcam'))
    def clear_history(self):
        if QMessageBox.question(self,'Clear local history?','Delete the saved daily totals?',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No)==QMessageBox.StandardButton.Yes:
            self.store.clear(); self.bars.values=self.store.week(); self.bars.update()
    def save_history(self):
        try: self.store.save()
        except OSError: self.banner.setText('Could not save local totals. Live monitoring can continue.')
    def nativeEvent(self,eventType,message):
        if sys.platform=='win32':
            from ctypes.wintypes import MSG
            msg=MSG.from_address(int(message))
            if (msg.message==0x02B1 and msg.wParam in (6,7)) or (msg.message==0x0218 and msg.wParam==4):
                self.stop_monitor()  # logoff / lock / suspend. Resume requires explicit user action.
        return super().nativeEvent(eventType,message)
    def closeEvent(self,event):
        self.stopping=True
        if self.starting:
            event.ignore(); QTimer.singleShot(300,self.close); return
        if self.worker and self.worker.isRunning():
            self.worker.stop(); event.ignore(); QTimer.singleShot(300,self.close); return
        if sys.platform=='win32': ctypes.windll.wtsapi32.WTSUnRegisterSessionNotification(int(self.winId()))
        self.save_history(); self.tray.hide(); event.accept()
