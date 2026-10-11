import math
import numpy as np
import cv2
from sitkind.core import Engine
from sitkind.vision import head_angles
from sitkind.scene import SceneGuard
from test_core import observation,calibrated

def test_head_orientation_matrix():
    theta=.3; c,s=math.cos(theta),math.sin(theta)
    m=np.array([[1,0,0,0],[0,c,-s,0],[0,s,c,0],[0,0,0,1.]])
    pitch,yaw,roll=head_angles(m)
    assert abs(pitch-theta)<1e-6
    assert abs(yaw)<1e-6 and abs(roll)<1e-6
    assert head_angles(np.zeros((4,4))) is None

def with_face_calibration():
    e=Engine(); t=0
    while e.phase!='ready' and t<40:
        o=observation(t); o.head_angles=(0.,0.,0.)
        e.update(o); t+=.2
    assert e.phase=='ready'
    return e,t

def test_sustained_pitch_uses_face_orientation():
    e,t=with_face_calibration(); alerts=[]
    for i in range(100):
        o=observation(t+i*.2); o.head_angles=(.45,0.,0.)
        alerts.append(e.update(o))
    assert sum(r.reminder for r in alerts)==1
    assert alerts[-1].detail=='Sustained head tilt'

def test_short_pitch_is_not_a_reminder():
    e,t=with_face_calibration()
    for i in range(100):
        o=observation(t+i*.2); o.head_angles=(.45 if i<15 else 0.,0.,0.)
        assert not e.update(o).reminder

def test_camera_move_requires_explicit_recalibration():
    e,t=calibrated(); o=observation(t); o.camera_moved=True
    assert e.update(o).state=='recalibrate'
    assert e.update(observation(t+.2)).state=='recalibrate'
    e.reset()
    assert e.update(observation(t+.4)).state=='calibrating'

def scene():
    rng=np.random.default_rng(42)
    frame=rng.integers(0,256,(240,320,3),dtype=np.uint8)
    return cv2.GaussianBlur(frame,(3,3),0)

def test_background_translation_triggers_guard():
    guard=SceneGuard(); frame=scene(); points=observation(0).points
    assert not guard.update(frame,0,points)
    shifted=cv2.warpAffine(frame,np.float32([[1,0,18],[0,1,0]]),(320,240),borderMode=cv2.BORDER_REFLECT)
    assert guard.update(shifted,.2,points)

def test_small_reversible_jitter_does_not_trigger_guard():
    guard=SceneGuard(); frame=scene(); points=observation(0).points
    assert not guard.update(frame,0,points)
    shifted=cv2.warpAffine(frame,np.float32([[1,0,2],[0,1,0]]),(320,240),borderMode=cv2.BORDER_REFLECT)
    for i in range(1,20):
        assert not guard.update(shifted if i%2 else frame,i*.2,points)

def test_missing_subject_does_not_guess_camera_motion():
    guard=SceneGuard(); frame=scene()
    assert not guard.update(frame,0,{})
    assert not guard.update(np.roll(frame,25,axis=1),.2,{})
