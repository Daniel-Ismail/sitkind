from pathlib import Path
import sys
import numpy as np
from .core import Point, Observation

NAMES = {0:'nose',2:'left_eye',5:'right_eye',7:'left_ear',8:'right_ear',
         11:'left_shoulder',12:'right_shoulder',13:'left_elbow',14:'right_elbow',
         15:'left_wrist',16:'right_wrist',23:'left_hip',24:'right_hip',
         25:'left_knee',26:'right_knee',27:'left_ankle',28:'right_ankle'}

def model_path(name):
    base = Path(getattr(sys,'_MEIPASS',Path(__file__).resolve().parent.parent))
    path = base/'models'/name
    if not path.is_file():
        raise FileNotFoundError(f'Model is missing: {name}. Build with the bundled model preparation script.')
    return path

class MediaPipeEngine:
    def __init__(self, model='full', face=True):
        import mediapipe as mp
        from mediapipe.tasks.python import BaseOptions
        from mediapipe.tasks.python.vision import PoseLandmarker, PoseLandmarkerOptions, RunningMode, FaceLandmarker, FaceLandmarkerOptions
        self.mp = mp
        self.pose = PoseLandmarker.create_from_options(PoseLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(model_path(f'pose_landmarker_{model}.task')),
                                     delegate=BaseOptions.Delegate.CPU),
            running_mode=RunningMode.VIDEO,num_poses=2,
            min_pose_detection_confidence=.6,min_pose_presence_confidence=.6,
            min_tracking_confidence=.6,output_segmentation_masks=False))
        self.face = None
        try:
            if face:
                self.face = FaceLandmarker.create_from_options(FaceLandmarkerOptions(
                    base_options=BaseOptions(model_asset_path=str(model_path('face_landmarker.task')),
                                             delegate=BaseOptions.Delegate.CPU),
                    running_mode=RunningMode.VIDEO,num_faces=1,
                    output_face_blendshapes=False,output_facial_transformation_matrixes=True))
        except Exception:
            self.pose.close()
            raise
        self.last_face = -10.
        self.face_cache = (None,None,None)
        self.last_ms = -1

    def infer(self, rgb, t):
        stamp = max(self.last_ms+1,int(t*1000)); self.last_ms = stamp
        result = self.pose.detect_for_video(self.mp.Image(image_format=self.mp.ImageFormat.SRGB,
                                                         data=np.ascontiguousarray(rgb)),stamp)
        # Do not switch silently between two people.
        if len(result.pose_landmarks) != 1:
            self.face_cache = (None,None,None)
            return Observation(t,{})
        points = {name:Point(result.pose_landmarks[0][i].x,result.pose_landmarks[0][i].y,
                            min(result.pose_landmarks[0][i].visibility,result.pose_landmarks[0][i].presence))
                  for i,name in NAMES.items()}
        gaze, width, angles = self.face_cache if t-self.last_face <= 1.25 else (None,None,None)
        if self.face and t-self.last_face >= .95:
            self.last_face = t
            gaze, width, angles = None, None, None
            faces = self.face.detect_for_video(self.mp.Image(image_format=self.mp.ImageFormat.SRGB,
                                                              data=np.ascontiguousarray(rgb)),stamp)
            if len(faces.face_landmarks) == 1:
                p = faces.face_landmarks[0]
                width = abs(p[234].x-p[454].x)
                if faces.facial_transformation_matrixes:
                    angles = head_angles(faces.facial_transformation_matrixes[0])
                def eye(a,b,top,bottom,iris):
                    dx,dy = p[b].x-p[a].x,p[bottom].y-p[top].y
                    if abs(dx)<.005 or abs(dy)<.003: return None
                    return ((p[iris].x-p[a].x)/dx,(p[iris].y-p[top].y)/dy)
                left,right = eye(33,133,159,145,468),eye(362,263,386,374,473)
                if left and right:
                    gaze = tuple((a+b)/2 for a,b in zip(left,right))
            self.face_cache = gaze, width, angles
        return Observation(t,points,gaze,width,angles)

    def close(self):
        self.pose.close()
        if self.face: self.face.close()


def head_angles(matrix):
    """Relative head-orientation features from the model's canonical-face transform."""
    r=np.asarray(matrix,dtype=float)[:3,:3].copy()
    lengths=np.linalg.norm(r,axis=0)
    if not np.isfinite(r).all() or np.any(lengths<1e-6): return None
    r/=lengths
    return (float(np.arcsin(np.clip(-r[1,2],-1,1))),
            float(np.arctan2(r[0,2],r[2,2])),
            float(np.arctan2(r[1,0],r[1,1])))
