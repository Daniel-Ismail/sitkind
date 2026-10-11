"""Camera-independent, timestamp-based posture policy. No image storage or networking."""
from dataclasses import dataclass, field
from collections import defaultdict
import math
import statistics as st

@dataclass(frozen=True)
class Point:
    x: float
    y: float
    confidence: float = 1.0

@dataclass
class Observation:
    t: float
    points: dict[str, Point]
    gaze: tuple[float, float] | None = None  # iris position, NOT calibrated screen gaze
    face_width: float | None = None
    head_angles: tuple[float, float, float] | None = None  # pitch, yaw, roll radians
    camera_moved: bool = False

@dataclass
class Settings:
    fps: int = 5
    sustain_seconds: float = 12
    cooldown_seconds: float = 120
    focus_minutes: int = 20
    break_seconds: int = 20
    baseline_cm: float = 60
    camera: int = 0
    model: str = 'full'
    chime: bool = True
    face_enabled: bool = True

@dataclass
class Result:
    state: str
    detail: str
    scope: str = 'Upper body only'
    deviation: float = 0
    reminder: bool = False
    distance_cm: float | None = None
    orientation: str = 'Unavailable'
    progress: int = 0

FLOORS = {'head_drop': .10, 'head_side': .12, 'shoulder_tilt': .08,
          'yaw': .16, 'scale': .13, 'torso': .12, 'gaze_x': .12, 'gaze_y': .12,
          'head_pitch': .22, 'head_yaw': .30, 'head_roll': .20}

def features(o: Observation):
    p = o.points
    def valid(*names):
        return all(n in p and p[n].confidence >= .65 and
                   math.isfinite(p[n].x) and math.isfinite(p[n].y) and
                   0 <= p[n].x <= 1 and 0 <= p[n].y <= 1 for n in names)
    # Require both ears rather than pretending an occluded head is well measured.
    if not valid('left_shoulder', 'right_shoulder', 'left_ear', 'right_ear', 'nose'):
        return None, 'Upper body only'
    ls, rs, le, re, nose = [p[n] for n in
        ('left_shoulder','right_shoulder','left_ear','right_ear','nose')]
    width = math.hypot(ls.x-rs.x, ls.y-rs.y)
    ew = abs(le.x-re.x)
    if width < .10 or ew < .035:
        return None, 'Upper body only'
    sx, sy = (ls.x+rs.x)/2, (ls.y+rs.y)/2
    ex, ey = (le.x+re.x)/2, (le.y+re.y)/2
    f = dict(head_drop=(ey-sy)/width, head_side=(ex-sx)/width,
             shoulder_tilt=(ls.y-rs.y)/width, yaw=(nose.x-ex)/ew, scale=width)
    scope = 'Upper body only'
    if valid('left_hip','right_hip'):
        lh, rh = p['left_hip'], p['right_hip']
        if (lh.y+rh.y)/2 > sy + .12:
            f['torso'] = (sx-(lh.x+rh.x)/2)/width
            scope = 'Upper body + torso'
    if o.gaze and all(math.isfinite(v) for v in o.gaze):
        f['gaze_x'], f['gaze_y'] = o.gaze
    if o.face_width and math.isfinite(o.face_width) and o.face_width > .02:
        f['face_width'] = o.face_width
    if o.head_angles and all(math.isfinite(v) for v in o.head_angles):
        f['head_pitch'], f['head_yaw'], f['head_roll'] = o.head_angles
    return f, scope

class Engine:
    def __init__(self, settings=None):
        self.settings = settings or Settings()
        self.reset()

    def reset(self):
        self.phase = 'baseline'
        self.samples = []
        self.motion = []
        self.center = {}
        self.threshold = {}
        self.valid_time = 0.
        self.last_t = None
        self.last_alert = -math.inf
        self.bad_since = None
        self.filtered = {}
        self.previous_state = 'unknown'

    def update(self, o: Observation) -> Result:
        if o.camera_moved:
            self.phase = 'needs_calibration'
            self.bad_since = None
            self.filtered.clear()
        if self.phase == 'needs_calibration':
            return Result('recalibrate','Camera view changed. Select Recalibrate before continuing.')
        dt = 0 if self.last_t is None else max(0., o.t-self.last_t)
        gap = dt > 1.5
        self.last_t = o.t
        f, scope = features(o)
        if gap or f is None:
            self.bad_since = None
            self.filtered.clear()
            if self.phase != 'ready':
                # Calibration requires contiguous reliable observations.
                self.valid_time = 0
                (self.samples if self.phase == 'baseline' else self.motion).clear()
            if f is None:
                return Result('unknown','Face and shoulders need a clear view',scope)
            dt = 0
        if self.phase != 'ready':
            self.valid_time += min(dt, .5)
            bucket = self.samples if self.phase == 'baseline' else self.motion
            bucket.append(f)
            duration = 15 if self.phase == 'baseline' else 10
            progress = min(100, int(self.valid_time/duration*100))
            detail = ('Sit comfortably upright; face the screen and breathe normally' if
                      self.phase == 'baseline' else
                      'Make small comfortable turns and leans, then return to centre')
            if self.valid_time >= duration and len(bucket) >= 20:
                if self.phase == 'baseline':
                    for key in FLOORS:
                        values = [v[key] for v in self.samples if key in v]
                        if len(values) < (5 if key.startswith('gaze_') or key in ('head_pitch','head_yaw','head_roll') else .8*len(self.samples)):
                            continue
                        med = st.median(values)
                        sigma = 1.4826*st.median(abs(v-med) for v in values)
                        if key in ('head_drop','head_side','yaw') and sigma > .10:
                            self.samples.clear(); self.valid_time = 0
                            return Result('calibrating','Too much movement. Restarting upright baseline',scope)
                        self.center[key] = med
                        self.threshold[key] = max(FLOORS[key], 3*sigma)
                    widths = [v['face_width'] for v in self.samples if 'face_width' in v]
                    if len(widths) >= 5:
                        self.center['face_width'] = st.median(widths)
                    self.phase = 'motion'; self.valid_time = 0
                else:
                    # Personal movement range may widen bounds, but cannot turn gross changes into normal.
                    for key in self.threshold:
                        deviations = sorted(abs(v[key]-self.center[key]) for v in self.motion if key in v)
                        if deviations:
                            q90 = deviations[int(.9*(len(deviations)-1))]
                            self.threshold[key] = max(self.threshold[key], min(2*FLOORS[key], .6*q90))
                    self.phase = 'ready'; self.filtered.clear()
            return Result('calibrating',detail,scope,progress=progress)

        # Time-based EMA; unavailable features removed to avoid reusing stale hips or gaze.
        alpha = 1-math.exp(-min(dt,1)/.55) if dt else 1
        self.filtered = {k: self.filtered.get(k,v)+alpha*(v-self.filtered.get(k,v)) for k,v in f.items()}
        z = {k: abs(self.filtered[k]-c)/self.threshold[k] for k,c in self.center.items()
             if k in self.filtered and k in self.threshold}
        turned = z.get('yaw',0) > 1 or z.get('head_yaw',0) > 1
        orientation = 'Head turned' if turned else 'Approximately forward'
        if max(z.get('gaze_x',0),z.get('gaze_y',0)) > 1:
            orientation = 'Eyes shifted (estimate)'
        keys = ['head_drop','head_side','shoulder_tilt','torso','scale','head_pitch','head_roll']
        # Turning confounds head and apparent size; shoulder/torso changes still count.
        if turned:
            keys = ['shoulder_tilt','torso']
        severity = max((z.get(k,0) for k in keys), default=0)
        reason = max(keys, key=lambda k:z.get(k,0))
        distance = None
        if not turned and 'face_width' in f and 'face_width' in self.center:
            distance = self.settings.baseline_cm*self.center['face_width']/f['face_width']
        if severity >= 1:
            if self.bad_since is None:
                self.bad_since = o.t
        elif severity < .7:  # hysteresis
            self.bad_since = None
        sustained = self.bad_since is not None and o.t-self.bad_since >= self.settings.sustain_seconds
        alert = sustained and o.t-self.last_alert >= self.settings.cooldown_seconds
        if alert:
            self.last_alert = o.t
        names = {'head_drop':'Head position changed', 'head_side':'Sideways head shift',
                 'shoulder_tilt':'Shoulders tilted', 'torso':'Torso leaning', 'scale':'Distance or body position changed',
                 'head_pitch':'Sustained head tilt', 'head_roll':'Sustained sideways head tilt'}
        state = 'adjust' if sustained else ('moving' if self.bad_since is not None or turned else 'good')
        detail = names[reason] if sustained else ('Allowing a brief movement' if state=='moving' else 'Within your calibrated range')
        if 'torso' not in self.center and scope == 'Upper body + torso':
            scope = 'Upper body only (torso not calibrated)'
        return Result(state,detail,scope,severity,alert,distance,orientation)

class FocusTimer:
    """Counts observed presence; absence is not claimed to prove a 20-ft eye break."""
    def __init__(self, settings):
        self.s = settings
        self.elapsed = 0.
        self.last_t = None
        self.break_until = None
        self.due = False

    def start_break(self, now):
        self.break_until = now+self.s.break_seconds
        self.due = False

    def update(self, now, present, enabled=True):
        dt = 0 if self.last_t is None else max(0,now-self.last_t)
        self.last_t = now
        if self.break_until is not None:
            if now >= self.break_until:
                self.elapsed = 0.; self.break_until = None
            return False
        if present and enabled and dt < 1.5:
            self.elapsed += dt
        if enabled and self.elapsed >= self.s.focus_minutes*60 and not self.due:
            self.due = True
            return True
        return False
