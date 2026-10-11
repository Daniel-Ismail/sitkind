"""Build validation only: no camera access, frames are synthetic and never stored."""
import json,sys
from pathlib import Path

def run(report):
    result={'passed':False,'checks':[],'scope':'Dependency/model smoke test only; no camera or performance validation.'}
    try:
        import numpy as np
        from .vision import MediaPipeEngine
        if sys.platform=='win32':
            from winrt.windows.media.capture import MediaCapture,MediaCaptureInitializationSettings,StreamingCaptureMode
            result['checks'].append('WinRT video capture types imported')
        model=MediaPipeEngine('full',True)
        try:
            obs=model.infer(np.zeros((480,640,3),dtype=np.uint8),0)
            if obs.points: raise RuntimeError('Unexpected person in blank frame')
            result['checks'].append('Full and face models initialized; blank frame returns no person')
        finally: model.close()
        result['passed']=True
    except Exception as exc:
        result['error']=f'{type(exc).__name__}: {exc}'
    Path(report).write_text(json.dumps(result,indent=2),encoding='utf-8')
    return 0 if result['passed'] else 1
