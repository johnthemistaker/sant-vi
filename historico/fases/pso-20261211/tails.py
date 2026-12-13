"""Additional independent zero-lead trials to resolve high outliers.
Same cases as the main campaign, including first-use order and repeat binds."""
from compare import *
def repeat():
    lock=Path('C:/ReC-relatorios/_work/orq/lock-pesado.txt').read_text(encoding='utf-8-sig')
    assert f'pid={os.getppid()}' in lock.splitlines()
    assert EXE['A'].stem in ('sant-a','sant-b') and EXE['B'].stem in ('sant-b','sant-f')
    root=sys.argv[1]
    assert re.fullmatch('[a-z0-9-]+', root)
    out=BASE/'evidence'/root
    out.mkdir(exist_ok=False)
    (out/'binaries.json').write_text(json.dumps({k:[str(v),sha(v)] for k,v in EXE.items()},indent=2))
    for i in range(12):
        for scenario,hits,waste in [('nolead',18,3),('wrong',0,12)]:
            cfg=dict(n=24,hits=hits,waste=waste,lead=0,salt=12121991+7919*i+17*waste+int(os.environ.get("SANT_TAIL_OFFSET",0)),rounds=64)
            order='AB' if i%2==0 else 'BA'
            result={}
            for k in order:
                settings=dict(cfg)
                if EXE['A']==EXE['B'] and k=='A':settings['LARP_PSO_AHEAD']=0
                result[k]=run(EXE[k],SSD/root/f'{scenario}{i:02d}'/k,settings)
            assert result['A']['hash']==result['B']['hash']
            print(scenario,i,order,*[(x['wait_us'],x['p99'],x['made']) for x in result.values()],flush=True)
            with (out/'pairs.jsonl').open('a') as stream:
                print(json.dumps(dict(scenario=scenario,id=i,sequence=order,config=cfg,**result)),file=stream)
if __name__=='__main__':repeat()

