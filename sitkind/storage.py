"""Only daily aggregate seconds. No landmarks, video, or identity data."""
import json, os, math
from pathlib import Path
from datetime import date,timedelta

class Store:
    def __init__(self,root=None):
        self.root=Path(root or Path(os.getenv('LOCALAPPDATA',Path.home()/'.local/share'))/'SitKind')
        self.root.mkdir(parents=True,exist_ok=True)
        self.path=self.root/'summary.json'
        try:
            if self.path.stat().st_size>128*1024: raise ValueError('Oversized history')
            data=json.loads(self.path.read_text())
            self.days={}
            if isinstance(data,dict):
                cutoff=(date.today()-timedelta(days=89)).isoformat()
                for key,row in data.items():
                    if not isinstance(key,str) or not isinstance(row,dict): continue
                    try: day=date.fromisoformat(key)
                    except ValueError: continue
                    if not cutoff<=key<=date.today().isoformat(): continue
                    clean={}
                    for bucket in ('good','adjust','other'):
                        v=row.get(bucket,0)
                        clean[bucket]=float(v) if isinstance(v,(int,float)) and math.isfinite(v) and 0<=v<=86400 else 0.
                    self.days[key]=clean
        except (OSError,ValueError): self.days={}
    def add(self,state,seconds):
        if not 0<seconds<1.5: return
        key=date.today().isoformat()
        row=self.days.setdefault(key,{'good':0.,'adjust':0.,'other':0.})
        bucket=state if state in ('good','adjust') else 'other'
        row[bucket]=float(row.get(bucket,0))+seconds
    def week(self):
        result=[]
        for offset in range(6,-1,-1):
            d=date.today()-timedelta(days=offset); r=self.days.get(d.isoformat(),{})
            g,b=r.get('good',0),r.get('adjust',0)
            result.append((d.strftime('%a'),100*g/(g+b) if g+b else None))
        return result
    def save(self):
        cutoff=(date.today()-timedelta(days=89)).isoformat()
        self.days={k:v for k,v in self.days.items() if k>=cutoff}
        temp=self.path.with_suffix('.tmp')
        temp.write_text(json.dumps(self.days),encoding='utf-8'); os.replace(temp,self.path)
    def clear(self):
        self.days={}; self.save()
