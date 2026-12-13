"""Offline only. All inputs synthetic. Does not invoke a title, loader, launcher or UI."""
import ctypes as c, hashlib, os, re, time, json, statistics as st, subprocess, shutil, sys
from pathlib import Path
BASE=Path(__file__).resolve().parent
SSD=Path('C:/Sant-VI-dev/pso-20261211')
EXE={'A':SSD/(os.environ.get('SANT_CONTROL','sant-a')+'.exe'),'B':SSD/(os.environ.get('SANT_EXPERIMENT','sant-b')+'.exe')}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
class PMC(c.Structure):
    _fields_=[('cb',c.c_uint32),('faults',c.c_uint32)]+[(s,c.c_size_t) for s in 'peakws ws pp p pnp np commit peakcommit private'.split()]
def run(exe,folder,inputs,mode='replay'):
    env={k:v for k,v in os.environ.items() if not k.startswith(('SANT_','LARP_'))}
    env.update({'LARP_LAZY_PIPELINES':'1','LARP_WAIT_PIPELINES':'1','LARP_PSO_SEED':str(folder/'seed.txt'),
                'SANT_FIXTURE':str(folder),'TEMP':str(folder),'TMP':str(folder),'RUST_BACKTRACE':'0'})
    for k,v in inputs.items():
        env[k if k.startswith('LARP_') else 'SANT_'+k.upper()]=str(v)
    folder.mkdir(exist_ok=False,parents=True)
    cache=inputs.get('initial')
    if cache:
        shutil.copytree(cache,folder/'cache/blobs')
        if inputs.get('damage',0):
            p=sorted((folder/'cache/blobs').glob('??/*'))[0]
            payload=bytearray(p.read_bytes());payload[-1]^=1;p.write_bytes(payload)
    if 'history' in inputs:
        (folder/'cache').mkdir(exist_ok=True)
        shutil.copyfile(inputs['history'],folder/'cache/first-use-v1.txt')
    log=folder/'run.txt'
    start=time.perf_counter()
    with log.open('wb') as f:
        p=subprocess.Popen([str(exe),'--ignored','--exact','pipeline::replay::'+mode,'--nocapture'],env=env,cwd=folder,stdout=f,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
        peakws=peakcommit=0
        while p.poll() is None:
            m=PMC();m.cb=c.sizeof(m)
            if c.windll.psapi.GetProcessMemoryInfo(c.c_void_p(int(p._handle)),c.byref(m),m.cb):
                peakws=max(peakws,m.peakws);peakcommit=max(peakcommit,m.peakcommit)
            if time.perf_counter()-start>100:
                p.kill();p.wait();raise RuntimeError(log)
            time.sleep(.01)
        clocks=[c.c_uint64() for _ in range(4)]
        if not c.windll.kernel32.GetProcessTimes(c.c_void_p(int(p._handle)),*[c.byref(x) for x in clocks]):raise OSError('times')
        cpu=(clocks[2].value+clocks[3].value)/10000
    raw=log.read_text(errors='replace')
    if p.returncode!=0 or '1 passed' not in raw: raise ValueError(str(log)+'\n'+raw[-2500:])
    if mode=='inputs':return
    values=re.search(r'RESULT (.+)',raw)[1].split()
    row={k:(v if k=='hash' else int(v)) for k,v in map(lambda s:s.split('='),values)}
    if staging:=re.search(r'STAGED reads=(\d+) hits=(\d+) bytes=(\d+) unused=(\d+)',raw):
        row.update(zip(('files','read_hits','staged_bytes','orphans'),map(int,staging.groups())))
    row.update(peakws=peakws,peakcommit=peakcommit,cpu_ms=cpu,wall_ms=(time.perf_counter()-start)*1000,
               blob_bytes=sum(x.stat().st_size for x in (folder/'cache/blobs').glob('??/*')),order=json.loads(re.search(r'ORDER (\[.*?\])',raw)[1]))
    assert 'NVIDIA GeForce RTX 5060 Ti' in raw and min(peakws,peakcommit)>0
    return row
def main():
    lock=Path('C:/ReC-relatorios/_work/orq/lock-pesado.txt').read_text(encoding='utf-8-sig')
    assert f'pid={os.getppid()}' in lock.splitlines(), "use the heavy queue"
    assert all(p.stem in ('sant-a','sant-b','sant-f','sant-test-a','sant-test-b') for p in EXE.values())
    tag=sys.argv[1]
    assert re.fullmatch('[A-Za-z0-9_-]+',tag)
    out=BASE/'evidence'/tag; out.mkdir(exist_ok=False)
    cases=SSD/tag;cases.mkdir(exist_ok=False)
    manifest={k:[str(v),sha(v)] for k,v in EXE.items()}
    (out/'binaries.json').write_text(json.dumps(manifest,indent=2))
    print(manifest,flush=True)
    def arms(scenario,idx,**opt):
        if sys.argv[2]=='main': opt['salt']+=int(os.environ.get('SANT_OFFSET',0))
        pair={}
        order='AB' if idx%2==0 else 'BA'
        prefix=cases/f'{scenario}{idx:02d}'
        if opt.pop('native',False):
            dxbc=prefix/'sm5'
            run(EXE['A'],dxbc,opt,mode='inputs')
            opt['bytecode']=dxbc
        for arm in order:
            cfg=dict(opt)
            if sys.argv[2]=='reads' and arm=='A':cfg['LARP_PSO_READ_AHEAD']=0
            row=run(EXE[arm],prefix/arm,cfg)
            pair[arm]=row
            print(f"{scenario} {idx} {arm} wait={row['wait_us']} submit={row['submit_us']} made={row['made']} disk={row['loaded']} before={row['before']} ahead_skip={row['passed']} driver={row['driver_us']} front={row['front_us']}",flush=True)
        assert pair['A']['hash']==pair['B']['hash']
        with (out/'pairs.jsonl').open('a') as stream:
            print(json.dumps(dict(scenario=scenario,id=idx,sequence=order,config=opt,**pair),default=str),file=stream)
        return prefix
    if sys.argv[2]=='main':
        for i in range(8):
            # Same source bytes for both arms of a pair. New salt across pairs.
            arms('cold',i,n=48,hits=36,waste=6,salt=428883+i*1543,rounds=96,lead=750)
            stem=arms('driver',i,n=64,hits=48,waste=8,salt=829301+i*1531,rounds=112,lead=120,native=True)
            arms('cached',i,n=64,hits=64,waste=0,salt=829301+i*1531,rounds=112,lead=120,bytecode=stem/'sm5',initial=stem/'A/cache/blobs')
        for i in range(4):
            arms('nolead',i,n=24,hits=18,waste=3,lead=0,rounds=64,salt=614312+i*73)
            arms('wrong',i,n=24,hits=0,waste=12,lead=0,rounds=64,salt=611802+i*79)
            arms('full',i,n=32,hits=32,waste=0,lead=800,rounds=80,salt=719024+i*83)
    elif sys.argv[2]=='pilot':
        for i in range(2):
            stem=arms('driver',i,n=64,hits=48,waste=8,salt=447111+i*1433,rounds=112,lead=120,native=True)
            arms('cached',i,n=64,hits=64,waste=0,salt=447111+i*1433,rounds=112,lead=120,bytecode=stem/'sm5',initial=stem/'A/cache/blobs')
        arms('cold',0,n=48,hits=36,waste=6,salt=987123,rounds=96,lead=750)
    elif sys.argv[2] in ('reads','variants'):
        for i in range(8):
            stem=SSD/os.environ.get('SANT_DATA','clean')/f'driver{i:02d}'
            arms('cached',i,n=64,hits=64,waste=0,salt=829301+i*1531+int(os.environ.get("SANT_OFFSET",0)),rounds=112,lead=120,bytecode=stem/'sm5',initial=stem/'A/cache/blobs')
            if sys.argv[2]=='variants':
                arms('wrong',i,n=24,hits=0,waste=12,lead=0,rounds=64,salt=611802+i*79)
    elif sys.argv[2]=='stress':
        checks=[]
        def check(label,**kw):
            cfg=dict(n=12,rounds=48,hits=12,waste=0,salt=712301,lead=400,dup=1)
            cfg.update(kw)
            row=run(EXE['B'],cases/label,cfg)
            print(label,row,flush=True)
            checks.append(dict(label=label,config=cfg,result=row))
            (out/'stress.json').write_text(json.dumps(checks,indent=1,default=str))
            return row
        for idx in range(5):
            r=check(f'collision{idx}',race=8,fault=1,lead=idx*10)
            assert r['calls']==12
        r=check('expire',expire=1)
        assert r['made']==12 and r['loaded']>0
        r=check('pressure',pressure=1)
        assert r['before']==0 and r['made']==12
        r=check('disabled',LARP_PSO_AHEAD=0)
        assert r['before']==0 and not (cases/'disabled/cache/first-use-v1.txt').exists()
        r=check('corrupt',initial=cases/'disabled/cache/blobs',damage=1)
        assert r['loaded']==11 and r['made']==1
        r=check('missing',LARP_PSO_SEED=cases/'missing.txt')
        assert r['before']==0
        r=check('learned',LARP_PSO_SEED=cases/'missing.txt',history=cases/'missing/cache/first-use-v1.txt')
        assert r['before']>0
        r=check('overflow',n=80,hits=80,waste=0,rounds=32,lead=1700)
        assert r['made']==80 and r['loaded']>=16
        r=check('shutdown',hits=0,waste=60,n=4,rounds=48,lead=20)
        assert r['calls']>=4
    else:raise ValueError(sys.argv[2])
if __name__=='__main__':main()

