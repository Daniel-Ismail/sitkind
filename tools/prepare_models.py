"""Developer-only download step. Never imported or bundled by the application."""
import argparse, hashlib, json, urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]/'models'
URL='https://storage.googleapis.com/mediapipe-models'

def main():
    p=argparse.ArgumentParser(); p.add_argument('--all',action='store_true'); args=p.parse_args()
    ROOT.mkdir(exist_ok=True)
    names=['lite','full','heavy'] if args.all else ['full']
    downloads={f'pose_landmarker_{n}.task':f'{URL}/pose_landmarker/pose_landmarker_{n}/float16/1/pose_landmarker_{n}.task' for n in names}
    downloads['face_landmarker.task']=f'{URL}/face_landmarker/face_landmarker/float16/1/face_landmarker.task'
    lock={}
    existing=ROOT/'models.lock.json'
    if existing.exists(): lock=json.loads(existing.read_text())
    for name,url in downloads.items():
        path=ROOT/name
        if not path.exists():
            temp=path.with_suffix('.download')
            with urllib.request.urlopen(url,timeout=90) as source,temp.open('wb') as target:
                while chunk:=source.read(1024*1024): target.write(chunk)
            if temp.stat().st_size<100000: raise RuntimeError('Unexpected model response')
            temp.replace(path)
        digest=hashlib.sha256(path.read_bytes()).hexdigest()
        if name in lock and lock[name]['sha256']!=digest: raise RuntimeError(f'Model changed: {name}')
        lock[name]={'url':url,'sha256':digest}
        print(name,digest)
    existing.write_text(json.dumps(lock,indent=2))
if __name__=='__main__': main()
