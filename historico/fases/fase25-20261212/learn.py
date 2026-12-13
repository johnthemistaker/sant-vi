"""Read private observations only after their session ends. Never mutate an A/B seed.
Output SANTCAT1 is advisory, mismatched descriptors and container keys still fail closed."""
from pathlib import Path
import sys,hashlib,json,os,re,collections
from training import digest,table,identity,writecat,root,ab,store,sha

def epoch():
    # Stable per title, generation, adapter/driver trial contract and physical inputs.
    state=json.loads((ab/'estado.json').read_text())
    commitments=[state['cache/pipelines/'+p][1] for p in ('created-pipelines.bin','created-shaders.bin')]
    return hashlib.sha256(('|'.join(['F25V1','SeriesX-1080-DLSS-K','5060TI-621.40',sha(ab/'estado.json')]+commitments)).encode()).hexdigest()
def records(path,expected):
    if path.stat().st_size>2<<20:raise ValueError('oversized journal')
    header,body=path.read_bytes().split(b'\n',1)
    if header!=f'SANTCOST1 {expected} {digest(body)}'.encode():raise ValueError('epoch/version/digest')
    result={}
    for line in body.decode('ascii').splitlines():
        base,q,first,tries,cached,cold,dxil,wait,hit=line.split()
        if not re.fullmatch('[a-f0-9]{32}',base) or q not in ('0','1') or hit not in ('0','1'):raise ValueError('identity')
        first,tries,cached,cold,dxil,wait=map(int,(first,tries,cached,cold,dxil,wait))
        if any(v<0 or v>=2**64 for v in (first,tries,cached,cold,dxil,wait)):raise ValueError('bad counters')
        k=identity(base,int(q))
        if k in result or len(result)>=8192:raise ValueError('duplicate/oversized history')
        result[k]=dict(base=base,quad=q=='1',first=first,cached=cached,cold=cold,translate=dxil,wait=wait,used=first<2**64-1,hit=hit=='1')
    return result
def feedback(rows,index,history):
    votes={x['key']:dict(x) for x in rows}
    for j in history[-8:]:
        for key,r in j.items():
            if not r['used'] or r['base'] not in index:continue
            # Only a main-thread request can promote an unseen recipe.
            measured=max(r['wait'],max(r['cold'],r['cached'])+r['translate'])
            if measured<40000:continue
            if key not in votes:
                votes[key]=dict(key=key,base=r['base'],quad=r['quad'],phase=3,priority=0)
    for key,r in votes.items():
        uses=0
        for j in history[-8:]:
            item=j.get(key)
            if not item or not item['used']:
                r['priority']=max(1, r['priority']*7//8)
                continue
            uses+=1
            # Retained hits do not turn expensive historical misses into zeros.
            create=max(item['cached'],item['cold'])
            ms=min(30000,max(create+item['translate'],item['wait'])//1000)
            observed=ms*(4+min(uses,4))//4
            r['priority']=max(1,observed,r['priority'] if item['hit'] else r['priority']*9//10)
            r['phase']=min(r['phase'],0 if item['first']<240 else 1 if item['first']<3000 else 2 if item['first']<5500 else 3)
    return sorted(votes.values(),key=lambda r:(-r['priority'],r['phase'],r['key']))[:96]
def refresh(sessions,dest):

    version=epoch()
    history=collections.deque(maxlen=8)
    for run in sorted(sessions.glob('20*')):
        if not (run/'logs/exit.json').exists() or not (run/'fim.json').exists():continue
        if run.is_junction() or run.is_symlink() or json.loads((run/'logs/exit.json').read_text(encoding='utf-8-sig')).get('exit')!=0:continue
        cfg=json.loads((run/'logs/config.json').read_text(encoding='utf-8-sig'))
        if cfg['profile'] not in ('B30','B40','B-train','B-trace') or cfg['image']!=sha(ab/'estado.json'):continue
        if cfg['environment'].get('LARP_PSO_EPOCH')!=version:continue
        path=run/'logs/costs.s25'
        if not path.exists():continue
        history.append(records(path,version))
    history=list(history)
    index=table()
    new=feedback(json.loads((root/'evidence/selection.json').read_text()),index,history)
    dest.parent.mkdir(exist_ok=True,parents=True)
    if dest.exists():raise RuntimeError('Refusing to overwrite an existing training generation')
    writecat(index,new,dest)
    print('SANTCAT1',len(history),'sessions',len(new),'recipes',sha(dest))
if __name__=='__main__':
    sessions=Path('C:/Sant-VI-dev/fase25-20261212/sessoes')
    if len(sys.argv)!=2 or not re.fullmatch(r'\d{8}-\d{6}-[0-9a-f]{12}',sys.argv[1]):raise ValueError('private session id')
    current=sessions/sys.argv[1]
    if not current.is_dir() or current.is_junction():raise ValueError(current)
    refresh(sessions,current/'logs/trained.f2')
