from resume import group,lines,root
from cpu import cpu
import json,statistics as st,sys
def compare(data,keys,fields):
    d=group(data,keys+['fast'],fields)
    assert len(data)==96
    table={}
    for k in sorted(set(x.rsplit('/',1)[0] for x in d)):
        a,b=({int(r['pair']):r for r in data if '/'.join(r[z] for z in keys+['fast'])==k+'/'+f} for f in '01')
        assert set(a)==set(b)==set(range(12))
        table[k]={}
        for m in fields:
            diff=[int(b[i][m])-int(a[i][m]) for i in range(12)]
            table[k][m]=dict(A=d[k+'/0'][m],B=d[k+'/1'][m],median_delta=st.median(diff),lower=sum(x<0 for x in diff))
    return table
def main(tag):
    previous=cpu('cpu1')
    assert previous==json.loads((root/'evidence/cpu.json').read_text())
    a=lines(tag,'RETIRE')
    b=lines(tag,'EDGE')
    result=dict(cpu1=previous,retire=compare(a,['n','spins','reader'],['ns','reads','p95ns']),edges=compare(b,['kind'],['ns']))
    for table in ('retire','edges'):
        for k,v in result[table].items():
            print(k,[(f,r['A'][0],r['B'][0],r['median_delta'],r['lower']) for f,r in v.items()])
    (root/'evidence'/('cpu-'+tag+'.json')).write_text(json.dumps(result,indent=2))
if __name__=='__main__': main(sys.argv[1] if len(sys.argv)>1 else 'F2-CPU-20261211-232246-914')
