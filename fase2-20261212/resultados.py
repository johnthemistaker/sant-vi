"""Reprocessa séries salvas sem iniciar executáveis de teste, tocar o cache ou a GPU."""
from pacote import lab,ev,load,save
import csv,statistics as st,re,json
from resume import results,lines
from cpu import cpu
from memory import replay
from consolidar import compare
def offline():
    logs=lab/'logs'
    mem=replay(next(logs.glob('memmix1-*.log')))
    base=results()
    assert mem==load(ev/'memory.json') and base==load(ev/'baseline-results.json')
    tag='F2-CPU-20261211-232246-914'
    latest=load(ev/('cpu-'+tag+'.json'))
    assert cpu('cpu1')==latest['cpu1']
    assert compare(lines(tag,'RETIRE'),['n','spins','reader'],['ns','reads','p95ns'])==latest['retire']
    assert compare(lines(tag,'EDGE'),['kind'],['ns'])==latest['edges']
    assert 'CATALOG_COUNT 63 bytes=2848611 quads=5' in next(logs.glob('p0b1-*.log')).read_text(encoding='utf-8-sig')
    fps=next(logs.glob('fps-field-*.log')).read_text(encoding='utf-8-sig')
    assert sorted(map(int,re.findall('FRAME_FIELD fps=([0-9]+) offset=0x660 desired_unchanged=true',fps)))==[30,40,60]
    t=list(csv.DictReader(next(ev.glob('timeline-*.tsv')).open(),delimiter='\t'))
    assert len(t)==1280 and all(row['dropped']=='0' for row in t)
    pairs=[json.loads(x) for x in (ev/'p0b-matrix1/pairs.jsonl').read_text().splitlines()]
    assert all(p['order']==('BA' if p['index']%2 else 'AB') for p in pairs)
    allrows=[]
    def pair(label,unit,a,b):
        assert a.keys()==b.keys() and len(a) in (6,12)
        x,y=st.median(a.values()),st.median(b.values())
        dif=[b[k]-a[k] for k in a]
        allrows.append([label,unit,len(a),x,y,round(100*(y/x-1),3) if x else '',st.median(dif),sum(v<0 for v in dif),min(dif),max(dif)])
    for mode in ('late','cached','writeonly'):
        for f in ('submit_us','wait_us','wall_ms','calls'):
            pair(mode+'/'+f,f.split('_')[-1],*[{p['index']:p[arm][f] for p in pairs if p['mode']==mode} for arm in 'AB'])
    for tag,prefix,cols,fields in [('cpu1','BATCH',['limit'],['us','locks']),('cpu1','SWEEP',['n','q','span'],['ns']),
            (tag,'EDGE',['kind'],['ns']),(tag,'RETIRE',['n','spins','reader'],['ns','reads','p95ns'])]:
        data=lines(tag,prefix)
        def key(r):return '/'.join(r[t] for t in cols)
        for name in sorted(set(key(r) for r in data)):
            for f in fields:
                pair(prefix+'/'+name+'/'+f,f,*[{int(r['pair']):int(r[f]) for r in data if key(r)==name and r['fast']==arm} for arm in '01'])
    with (ev/'pares.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f,delimiter=';')
        w.writerow(['serie','unidade','pares','mediana_A','mediana_B','variacao_pct','mediana_B_menos_A','B_menor','menor_delta','maior_delta'])
        w.writerows(allrows)
    print('Séries pareadas conferidas',len(allrows))
if __name__=='__main__':offline()
