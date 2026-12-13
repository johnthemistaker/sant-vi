"""Count physically empty pool blocks inferable from the existing SSD texheap dump."""
import json,re,sys
from pathlib import Path
POOL=re.compile(r'texture heap pool pool="(\w+)" blocks=(\d+) allocations=(\d+) reserved_bytes=(\d+) allocated_bytes=(\d+) largest_free_range_bytes=(\d+)')
DXGI=re.compile(r"own memory in use (\d+) of a budget of (\d+), the PC's shared with the card in use (\d+) of (\d+)")
ANSI=re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
SIZE=dict(medium=16,rt_ds=32,small_4k=8,large=16,extra_large=32)
MIB=1<<20
def extract(path):
    records=[]
    pool_by_name={}
    dx={}
    for i,raw in enumerate(path.read_text(encoding='utf-8').splitlines(),1):
        line=ANSI.sub('',raw)
        if m:=DXGI.search(line):
            used,budget,shared,nonlocal_budget=map(int,m.groups())
            dx=dict(line=i,time_utc=line.split()[0],local=used,budget=budget,headroom=budget-used,
                    nonlocal_used=shared,nonlocal_budget=nonlocal_budget)
            pool_by_name={}
        elif (m:=POOL.search(line)) and dx and i<=dx['line']+5:
            n=m[1]
            blocks,allocs,reserved,used,largest=map(int,m.groups()[1:])
            if reserved != blocks*SIZE[n]*MIB:
                raise ValueError(f'unexpected block size at {i} ({n})')
            empty_min=int(blocks>0 and largest==SIZE[n]*MIB)*SIZE[n]
            pool_by_name[n]=dict(blocks=blocks,allocs=allocs,reserved=reserved/MIB,
                                 used=used/MIB,largest=largest/MIB,empty_min=empty_min)
            if len(pool_by_name)==len(SIZE):
                free=sum(p['reserved']-p['used'] for p in pool_by_name.values())
                empty=sum(p['empty_min'] for p in pool_by_name.values())
                records.append(dict(**dx,free_mib=free,observed_empty_mib=empty,classes=pool_by_name))
    return records
records=extract(Path(sys.argv[1]))
peak=max(records,key=lambda r:r['local'])
near=[r for r in records if r['headroom']<=544]
report=dict(records=len(records),spare_records=sum(r['observed_empty_mib']>0 for r in records),
            max_observed_empty_mib=max(r['observed_empty_mib'] for r in records),peak=peak,near=near)
Path(sys.argv[2]).write_text(json.dumps(report|{'all':records},indent=2)+'\n',encoding='utf8')
print(json.dumps({**report,'near':[{k:v for k,v in p.items() if k!='classes'} for p in near]}))

