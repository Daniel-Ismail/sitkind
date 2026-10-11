"""Replay exactly the same video/timestamps through all candidates and the shipping policy.
No model downloads. Inputs are explicit, local, consented developer recordings.
"""
import argparse, json, time, sys, statistics, platform, hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
from sitkind.core import Engine,Settings,Observation,Point,features

class YoloOnnx:
    """Ultralytics YOLO11n-pose raw ONNX: [1,56,8400], 640x640, no embedded NMS."""
    def __init__(self,path):
        import onnxruntime as ort
        if not Path(path).is_file(): raise FileNotFoundError(path)
        opts=ort.SessionOptions(); opts.intra_op_num_threads=1; opts.inter_op_num_threads=1
        self.session=ort.InferenceSession(path,sess_options=opts,providers=['CPUExecutionProvider'])
    def infer(self,rgb,t):
        import cv2
        h,w=rgb.shape[:2]; scale=min(640/w,640/h); nw,nh=round(w*scale),round(h*scale)
        dx,dy=(640-nw)//2,(640-nh)//2
        canvas=np.full((640,640,3),114,np.uint8); canvas[dy:dy+nh,dx:dx+nw]=cv2.resize(rgb,(nw,nh))
        inp=canvas.transpose(2,0,1)[None].astype(np.float32)/255
        raw=self.session.run(None,{self.session.get_inputs()[0].name:inp})[0]
        if raw.ndim!=3 or raw.shape[1]!=56: raise ValueError(f'Expected raw [1,56,N] pose ONNX, got {raw.shape}')
        rows=raw[0].T; rows=rows[rows[:,4]>.6]
        if not len(rows): return Observation(t,{})
        boxes=[[float(r[0]-r[2]/2),float(r[1]-r[3]/2),float(r[2]),float(r[3])] for r in rows]
        keep=cv2.dnn.NMSBoxes(boxes,rows[:,4].tolist(),.6,.45)
        if len(keep)!=1: return Observation(t,{})
        row=rows[int(np.asarray(keep).flatten()[0])]; k=row[5:].reshape(17,3)
        indices={0:'nose',3:'left_ear',4:'right_ear',5:'left_shoulder',6:'right_shoulder',11:'left_hip',12:'right_hip'}
        return Observation(t,{name:Point(float((k[i,0]-dx)/scale/w),float((k[i,1]-dy)/scale/h),float(k[i,2])) for i,name in indices.items()})
    def close(self): del self.session

def run(args):
    import cv2,psutil
    from sitkind.vision import MediaPipeEngine,model_path
    cv2.setNumThreads(1)
    labels=json.loads(Path(args.labels).read_text())
    if not isinstance(labels,list) or not labels: raise ValueError('Non-empty labels required')
    for segment in labels:
        if segment['end']<=segment['start'] or segment['label'] not in ('baseline','motion','good','poor','transient','away','occluded'):
            raise ValueError('Invalid label segment')
    model=YoloOnnx(args.model_file) if args.engine=='yolo' else MediaPipeEngine(args.engine,args.advanced)
    model_file=Path(args.model_file) if args.engine=='yolo' else model_path(f'pose_landmarker_{args.engine}.task')
    engine=Engine(Settings(fps=args.fps))
    from sitkind.scene import SceneGuard
    guard=SceneGuard()
    cap=cv2.VideoCapture(str(Path(args.video).resolve()))
    if not cap.isOpened(): model.close(); raise RuntimeError('Cannot read video')
    fps=cap.get(cv2.CAP_PROP_FPS)
    if fps<=0: raise RuntimeError('Missing video frame rate')
    frames=int(cap.get(cv2.CAP_PROP_FRAME_COUNT)); stride=max(1,round(fps/args.fps))
    process=psutil.Process(); cpustart=process.cpu_times(); wall=time.perf_counter()
    latency=[]; alerts=[]; observations=[]; rss=0; states=[]; last_feature=None; deltas=[]
    processed=0; frame_number=0
    try:
        while frame_number<frames:
            ok,bgr=cap.read()
            if not ok: break
            t=frame_number/fps; frame_number+=1
            if (frame_number-1)%stride: continue
            if args.realtime:
                time.sleep(max(0,wall+t-time.perf_counter()))
            h,w=bgr.shape[:2]
            bgr=cv2.resize(bgr,(int(w*min(640/w,480/h)),int(h*min(640/w,480/h))))
            rgb=cv2.cvtColor(bgr,cv2.COLOR_BGR2RGB)
            before=time.perf_counter(); obs=model.infer(rgb,t)
            if args.advanced: obs.camera_moved=guard.update(rgb,t,obs.points)
            latency.append((time.perf_counter()-before)*1000); processed+=1
            result=engine.update(obs); states.append({'t':t,'state':result.state,'alert':result.reminder})
            if result.reminder: alerts.append(t)
            label=next((s['label'] for s in labels if s['start']<=t<s['end']),None)
            f,_=features(obs); observations.append((t,f is not None,label))
            if label=='good' and f and last_feature:
                deltas.append(abs(f['head_drop']-last_feature['head_drop']))
            last_feature=f if label=='good' else None
            rss=max(rss,process.memory_info().rss)
    finally:
        cap.release(); model.close()
    elapsed=time.perf_counter()-wall; cpu=process.cpu_times(); cpu_seconds=cpu.user+cpu.system-cpustart.user-cpustart.system
    poor=[s for s in labels if s['label']=='poor']; hit=[]; missed=0
    for segment in poor:
        # Event detection is policy state, separate from cooldown-limited notification.
        hits=[s['t'] for s in states if segment['start']<=s['t']<segment['end'] and s['state']=='adjust']
        if hits: hit.append(min(hits)-segment['start'])
        else: missed+=1
    false=[t for t in alerts if not any(s['start']<=t<s['end'] for s in poor)]
    evaluated=[v for v in observations if v[2] not in ('away','occluded',None)]
    summary={'engine':args.engine,'mode':'paced' if args.realtime else 'throughput (not background CPU)',
        'video_sha256':hashlib.sha256(Path(args.video).read_bytes()).hexdigest(),
        'model_sha256':hashlib.sha256(model_file.read_bytes()).hexdigest(),
        'platform':platform.platform(),'processor':platform.processor(),'logical_cpus':psutil.cpu_count(),
        'frames':processed,'effective_fps':processed/elapsed,'wall_seconds':elapsed,
        'inference_median_ms':statistics.median(latency) if latency else None,
        'inference_p95_ms':float(np.percentile(latency,95)) if latency else None,
        'normalized_cpu_percent':100*cpu_seconds/elapsed/(psutil.cpu_count() or 1),
        'peak_rss_mib':rss/2**20,'gpu_usage':'Not measured. CPU delegate selected; use WPR/GPUView for OS-level measurement.',
        'missed_poor_events':missed,'poor_events':len(poor),'detection_delay_seconds':hit,
        'false_reminders':len(false),'false_reminder_times':false,
        'false_reminders_per_replay_hour':len(false)/(frames/fps/3600) if frames else None,
        'visible_tracking_dropout_fraction':sum(not v[1] for v in evaluated)/len(evaluated) if evaluated else None,
        'stable_head_drop_frame_delta_median':statistics.median(deltas) if deltas else None,
        'calibration_completed':engine.phase=='ready','face_engine':'Enabled with camera-view guard' if args.advanced else 'Disabled for shared-landmark comparison'}
    Path(args.out).write_text(json.dumps({'summary':summary,'timeline':states},indent=2))
    print(json.dumps(summary,indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--video',required=True); p.add_argument('--labels',required=True)
    p.add_argument('--engine',choices=['lite','full','heavy','yolo'],required=True); p.add_argument('--model-file',default='models/yolo11n-pose.onnx')
    p.add_argument('--fps',type=int,default=5); p.add_argument('--realtime',action='store_true'); p.add_argument('--out',required=True); p.add_argument('--advanced',action='store_true')
    a=p.parse_args()
    if a.advanced and a.engine=='yolo': p.error('--advanced supports MediaPipe candidates only; use shared-landmark mode for YOLO comparison')
    if not 1<=a.fps<=30: p.error('fps must be 1..30')
    run(a)
