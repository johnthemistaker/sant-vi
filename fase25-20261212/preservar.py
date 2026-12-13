"""Only reads the four original runs. Use their inventory of record and the original log pins."""
from audit25 import *
def verify():
    pinned=load(ev/'sessions.json')
    evidence={}
    for name,hour in [('A','000346'),('B30','001033'),('B40','001613'),('09','005039')]:
        d,=list((ref.parent/'sessoes').glob('20261212-'+hour+'-*'))
        check(d)
        assert sha(d/'logs/play.err')==pinned[name]['sha256']
        before=load(d/'inicio.json')
        assert before==load(base/'estado.json')
        after=load(d/'fim.json')
        assert estado.inventory(d)==after
        assert all(after.get(rel)==row for rel,row in before.items() if rel.startswith('cache/pipelines/blobs/'))
        t=d/'logs/timeline.tsv'
        if name=='09':
            with t.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==load(ev/'timeline09.json')['digest']
        evidence[name]=dict(session=d.name,initial=len(before),final=len(after),logs=sha(d/'logs/play.err'),finalInventory=sha(d/'fim.json'))
        print(name,len(before),len(after),'verified',flush=True)
    write(ev/'preserved.json',json.dumps(evidence,indent=2))
if __name__=='__main__':verify()
