"""Dedicated capture thread with capacity-one overwrite slot; inference never queues video."""
import threading
import time
import sys
from dataclasses import replace
from PySide6.QtCore import QThread, Signal
from .core import Engine, Settings, Observation
from .vision import MediaPipeEngine
from .scene import SceneGuard

class LatestCamera(threading.Thread):
    def __init__(self,index):
        super().__init__(daemon=True)
        self.index=index; self.stop_event=threading.Event(); self.lock=threading.Lock()
        self.slot=None; self.error=None
    def run(self):
        import cv2
        cap=cv2.VideoCapture(self.index,cv2.CAP_MSMF if sys.platform=='win32' else cv2.CAP_ANY)
        try:
            if not cap.isOpened(): raise RuntimeError('Camera unavailable or permission denied.')
            cap.set(cv2.CAP_PROP_FRAME_WIDTH,640); cap.set(cv2.CAP_PROP_FRAME_HEIGHT,480)
            cap.set(cv2.CAP_PROP_FPS,15)
            while not self.stop_event.is_set():
                ok,bgr=cap.read()
                if not ok: raise RuntimeError('Camera disconnected, busy, or access was revoked.')
                # Some drivers ignore requested dimensions. Bound downstream copies explicitly.
                h,w=bgr.shape[:2]
                if w>640 or h>480:
                    bgr=cv2.resize(bgr,(int(w*min(640/w,480/h)),int(h*min(640/w,480/h))))
                with self.lock: self.slot=(time.monotonic(),bgr)
        except Exception as exc:
            self.error=str(exc)
        finally:
            cap.release()
            with self.lock: self.slot=None
    def take(self):
        with self.lock:
            value=self.slot; self.slot=None
            return value

class Monitor(QThread):
    changed=Signal(object,object,float) # Result, Observation, normalized process CPU
    failed=Signal(str)
    def __init__(self,settings: Settings):
        super().__init__(); self.settings=replace(settings)
        self.stop_event=threading.Event(); self.calibrate_event=threading.Event()
        self.camera=None
        self.result_lock=threading.Lock(); self.latest=None
    def stop(self):
        self.stop_event.set()
        if self.camera: self.camera.stop_event.set()
    def poll(self):
        with self.result_lock:
            result=self.latest; self.latest=None
            return result
    def run(self):
        import cv2,psutil
        cv2.setNumThreads(1)
        pose=None
        try:
            pose=MediaPipeEngine(self.settings.model,self.settings.face_enabled)
            engine=Engine(self.settings); guard=SceneGuard()
            self.camera=LatestCamera(self.settings.camera); self.camera.start()
            process=psutil.Process(); process.cpu_percent(None)
            last_cpu=time.monotonic(); cpu=0.; period=1/self.settings.fps
            last_frame=time.monotonic()
            while not self.stop_event.is_set():
                started=time.monotonic()
                if self.camera.error: raise RuntimeError(self.camera.error)
                if self.calibrate_event.is_set(): engine.reset(); guard.reset(); self.calibrate_event.clear()
                item=self.camera.take()
                if item:
                    t,bgr=item
                    if started-t<=.6:
                        rgb=cv2.cvtColor(bgr,cv2.COLOR_BGR2RGB)
                        obs=pose.infer(rgb,t)
                        obs.camera_moved=guard.update(rgb,t,obs.points)
                        del rgb,bgr,item
                        last_frame=started
                    else:
                        obs=Observation(started,{})
                else:
                    obs=Observation(started,{})
                if started-last_frame>5: raise RuntimeError('No fresh camera frames. Monitoring stopped.')
                result=engine.update(obs)
                if started-last_cpu>=2:
                    cpu=process.cpu_percent(None)/(psutil.cpu_count() or 1); last_cpu=started
                    if cpu>8: period=min(.5,period*1.15)
                    elif cpu<5: period=max(1/self.settings.fps,period/1.1)
                # Another bounded slot keeps a busy/minimized UI from accumulating results.
                with self.result_lock:
                    if self.latest and self.latest[0].reminder and result.state not in ('recalibrate','unknown','calibrating'):
                        result=replace(result,reminder=True)
                    self.latest=(result,obs,cpu)
                self.stop_event.wait(max(.005,period-(time.monotonic()-started)))
        except Exception as exc:
            self.failed.emit(str(exc))
        finally:
            if self.camera:
                self.camera.stop_event.set()
                self.camera.join(timeout=3)
                if self.camera.is_alive():
                    self.failed.emit('Camera driver did not close promptly. Exit the app before restarting monitoring.')
            if pose: pose.close()
