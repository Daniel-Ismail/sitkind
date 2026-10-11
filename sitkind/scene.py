"""Conservative camera-view change guard using background optical flow.
It signals a suspected view change, not proof that the camera physically moved.
"""
import cv2
import numpy as np

class SceneGuard:
    def __init__(self): self.reset()
    def reset(self):
        self.previous=None; self.mask=None; self.last_t=None
        self.displacement=np.zeros(2,dtype=np.float32)
    def update(self,rgb,t,points):
        gray=cv2.resize(cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY),(320,240))
        mask=np.full(gray.shape,255,np.uint8)
        valid=[p for p in points.values() if p.confidence>=.65]
        # Without a subject mask, don't confuse the user's movements with camera motion.
        if not valid:
            self.reset(); return False
        xs=[p.x for p in valid]; ys=[p.y for p in valid]
        x1=max(0,int((min(xs)-.15)*320)); x2=min(320,int((max(xs)+.15)*320))
        y1=max(0,int((min(ys)-.15)*240))
        mask[y1:,x1:x2]=0  # also exclude hidden arms/torso below visible shoulders
        changed=False
        if self.previous is not None and 0<t-self.last_t<1.5:
            corners=cv2.goodFeaturesToTrack(self.previous,80,.03,10,mask=self.mask)
            if corners is not None and len(corners)>=20:
                tracked,status,_=cv2.calcOpticalFlowPyrLK(self.previous,gray,corners,None,winSize=(21,21),maxLevel=3)
                if tracked is not None:
                    back,back_status,_=cv2.calcOpticalFlowPyrLK(gray,self.previous,tracked,None,winSize=(21,21),maxLevel=3)
                    if back is not None:
                        good=(status.ravel()>0)&(back_status.ravel()>0)&(np.linalg.norm(back-corners,axis=2).ravel()<1.5)
                        delta=(tracked-corners).reshape(-1,2)[good]
                        if len(delta)>=20:
                            median=np.median(delta,axis=0)
                            inliers=np.linalg.norm(delta-median,axis=1)<2
                            if inliers.mean()>=.8:
                                self.displacement+=median
                                changed=bool(np.linalg.norm(self.displacement)>12)
        else: self.displacement[:]=0
        self.previous=gray; self.mask=mask; self.last_t=t
        return changed
