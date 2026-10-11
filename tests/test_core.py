import math
from sitkind.core import *

def observation(t,drop=0,side=0,turn=0,hips=False):
    p={'left_shoulder':Point(.3,.55),'right_shoulder':Point(.7,.55),
       'left_ear':Point(.43+side,.3+drop),'right_ear':Point(.57+side,.3+drop),
       'nose':Point(.5+side+turn,.32+drop)}
    if hips: p.update(left_hip=Point(.36,.9),right_hip=Point(.64,.9))
    return Observation(t,p)

def calibrated(hips=False):
    e=Engine(); t=0
    while e.phase!='ready' and t<40:
        e.update(observation(t,hips=hips)); t+=.2
    assert e.phase=='ready'
    return e,t

def test_upper_body_when_desk_hides_hips():
    e,t=calibrated()
    result=e.update(observation(t))
    assert result.scope=='Upper body only' and result.state=='good'

def test_sustained_change_and_cooldown():
    e,t=calibrated(); notifications=[]
    for i in range(150):
        r=e.update(observation(t+i*.2,drop=.12))
        if r.reminder: notifications.append(i)
    assert r.state=='adjust' and len(notifications)==1
    assert notifications[0]>=60

def test_brief_look_down_never_reminds():
    e,t=calibrated()
    results=[e.update(observation(t+i*.2,drop=.12 if i<15 else 0)) for i in range(100)]
    assert not any(r.reminder for r in results)
    assert results[-1].state=='good'

def test_turn_does_not_use_confounded_head_position():
    e,t=calibrated()
    results=[e.update(observation(t+i*.2,side=.12,turn=.05)) for i in range(100)]
    assert not any(r.reminder for r in results)
    assert results[-1].orientation=='Head turned'

def test_occlusion_resets_sustained_timer():
    e,t=calibrated()
    for i in range(50): e.update(observation(t+i*.2,drop=.12))
    assert e.update(Observation(t+10,{})).state=='unknown'
    results=[e.update(observation(t+10.2+i*.2,drop=.12)) for i in range(30)]
    assert not any(r.reminder for r in results)

def test_gap_does_not_count_as_bad_time():
    e,t=calibrated()
    e.update(observation(t,drop=.12))
    assert not e.update(observation(t+60,drop=.12)).reminder

def test_unseen_hips_are_not_invented():
    e,t=calibrated(hips=True)
    assert e.update(observation(t,hips=True)).scope=='Upper body + torso'
    assert e.update(observation(t+.2)).scope=='Upper body only'
    assert 'torso' not in e.filtered

def test_bad_and_nan_landmarks_are_unknown():
    e,t=calibrated(); o=observation(t); o.points['nose']=Point(math.nan,.3)
    assert e.update(o).state=='unknown'
    o=observation(t+.2); o.points['left_ear']=Point(.4,.3,.2)
    assert e.update(o).state=='unknown'

def test_no_recalibration_into_sustained_bad_position():
    e,t=calibrated(); initial=e.center.copy()
    for i in range(500): e.update(observation(t+i*.2,drop=.12))
    assert e.center==initial

def test_focus_pauses_for_absence_and_needs_explicit_break():
    s=Settings(focus_minutes=1); f=FocusTimer(s)
    for t in range(60): assert not f.update(t,False)
    alerts=[f.update(60+i,True) for i in range(70)]
    assert sum(alerts)==1
    f.start_break(130)
    assert not f.update(150,True)
    assert f.elapsed==0 and f.break_until is None

def test_sparse_face_distance_calibration():
    e=Engine(); t=0
    while e.phase!='ready' and t<40:
        o=observation(t)
        if round(t*5)%5==0: o.face_width=.20; o.gaze=(.5,.5)
        e.update(o); t+=.2
    o=observation(t); o.face_width=.25
    assert e.update(o).distance_cm==48

def test_calibration_variation_is_personal():
    e=Engine(); t=0
    while e.phase!='ready' and t<40:
        e.update(observation(t,side=.03*math.sin(t*2))); t+=.2
    assert e.threshold['head_side']>=FLOORS['head_side']
