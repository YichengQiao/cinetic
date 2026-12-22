"""Compare grade preflight to the name resolution of the actual destination volume."""
import sys, tempfile, subprocess as sp, json, hashlib
from pathlib import Path
script=Path(sys.argv[1]).resolve()
def encode(path,color):
    sp.run(['ffmpeg','-v','error','-f','lavfi','-i',f'color={color}:size=128x72:rate=24:duration=0.25','-c:v','libx264',path],check=True)
def rgb(path):
    return tuple(sp.check_output(['ffmpeg','-v','error','-i',path,'-frames:v','1','-vf','scale=1:1,format=rgb24','-f','rawvideo','-']))
with tempfile.TemporaryDirectory(prefix='grade-names-') as d:
    root=Path(d)
    encode(root/'blue.mp4','blue')
    encode(root/'red.mp4','red')
    rows=[]
    for i,(a,b) in enumerate([('Shot','shot'),('Été','E\u0301te\u0301'),('컷','컷'),('photo','photO'),('résumé','resume'),('sun','sky'),('Σ','ς'),('I','ı'),('K','K'),('S','ſ'),('Ä','ä'),('海','海')]):
        work=root/str(i)
        for folder in ['a','b','check','out']:(work/folder).mkdir(parents=True)
        first=work/'a'/(a+'.mp4')
        second=work/'b'/(b+'.mp4')
        first.write_bytes((root/'blue.mp4').read_bytes())
        second.write_bytes((root/'red.mp4').read_bytes())
        left=a+'.natural.mp4'
        right=b+'.natural.mp4'
        (work/'check'/left).write_bytes(b'probe')
        same=(work/'check'/right).exists()
        p=sp.run(['node',script,'grade',first,second,'--out',work/'out','--no-check','--strength','0'],capture_output=True,timeout=40)
        outputs=list((work/'out').iterdir())
        colors=[rgb(o) for o in outputs]
        assert first.read_bytes()==(root/'blue.mp4').read_bytes()
        assert second.read_bytes()==(root/'red.mp4').read_bytes()
        ok=(p.returncode!=0 and b'same output' in p.stderr and not outputs) if same else (p.returncode==0 and len(outputs)==2 and any(c[0]>170 for c in colors) and any(c[2]>170 for c in colors))
        row=dict(pair=[a,b],same=same,status=p.returncode,colors=colors,ok=ok)
        rows.append(row)
        print(json.dumps(row,ensure_ascii=False),flush=True)
    print(sum(r['ok'] for r in rows),'of',len(rows),'matched',flush=True)
    if '--verify' in sys.argv:assert all(row['ok'] for row in rows)
