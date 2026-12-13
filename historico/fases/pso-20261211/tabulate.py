from pathlib import Path
import json,statistics as st,math,sys
from stats import stats
lab=Path(__file__).resolve().parent
ev=lab/'evidence'
names=[('final','driver','Bytecode pronto'),('final','cold','FXC e PSO'),('final','cached','Com blobs'),('final-reads','cached','Só leitura, off → on'),('final','full','Todos previstos'),('final','nolead','Sem folga, inicial'),('final','wrong','Nenhum acerto, inicial'),('final-tails','nolead','Sem folga, adicional'),('final-tails','wrong','Nenhum acerto, adicional')]
def fmt(n,digits=1):
    return f'{n:.{digits}f}'.replace('.',',')
def make():
    entries={}
    for folder in dict.fromkeys(k for k,_,_ in names):
        stats(folder)
        entries[folder]=list(map(json.loads,(ev/folder/'pairs.jsonl').read_text().splitlines()))
    def lines():
        tables=[
            ('Tempo no caminho crítico, ms',[('wait_us','Espera A → B',1000,1),('submit_us','Até o envio A → B',1000,1),('end_us','Até o fim do flush A → B',1000,1)]),
            ('Cauda de espera por PSO, ms',[('p95','p95 da execução',1000,2),('p99','p99 da execução',1000,2),('pool99','p99 agrupado',1000,2),('worst','Maior individual',1000,2),('count50','Pedidos ≥50 ms',1,0)]),
            ('Inicialização e custos deslocados',[('init_us','Dispositivo e recursos, ms',1000,1),('create_us','Criações antes da folga, ms',1000,3),('barrier_us','Barreira, µs',1,1),('cpu_ms','CPU total, ms',1,1),('flush','Após fence, ms',1000,3)]),
            ('Trabalho fora e dentro da demanda',[('before','Prontos antes do pedido',1,1),('calls','Criações com sucesso',1,1),('driver_us','Soma no driver, ms',1000,1),('front_us','Soma FXC, ms',1000,1),('wall_ms','Processo, ms',1,1)]),
            ('Memória, MiB',[('peakws','Working set',2**20,2),('peakcommit','Commit',2**20,2),('local_peak','DXGI local',2**20,2),('shared_peak','DXGI não local',2**20,2),('blob_bytes','Arquivos de blob',2**20,3)]),
        ]
        for title,cols in tables:
            yield '\n### '+title+'\n'
            yield '| Carga | Pares | '+' | '.join(t for _,t,_,_ in cols)+(' | B mais rápido até o envio' if cols[0][0]=='wait_us' else '')+' |'
            yield '|---|---:|'+'---:|'*(len(cols)+(cols[0][0]=='wait_us'))
            for folder,case,name in names:
                group=[r for r in entries[folder] if r['scenario']==case]
                def summary(arm,m,unit,digits):
                    items=[r[arm] for r in group]
                    waits=sorted(v for z in items for v in z['order'])
                    if m=='pool99':return fmt(waits[math.ceil(len(waits)*.99)-1]/unit,digits)
                    if m=='worst':return fmt(max(waits)/unit,digits)
                    if m=='count50':return str(sum(v>=50_000 for v in waits))
                    def val(item):
                        if m=='flush':return item['end_us']-item['fence_us']
                        if m in ('local_peak','shared_peak'):return max(item[m.split('_')[0]+str(i)] for i in range(4))
                        return item[m]
                    values=[val(z)/unit for z in items];med=st.median(values)
                    result=fmt(med,digits)
                    if m in ['wait_us','submit_us','p99']:result+=' ± '+fmt(st.median(abs(x-med) for x in values),digits)
                    return result
                cells=[' → '.join(summary(arm,m,u,n) for arm in 'AB') for m,_,u,n in cols]
                if cols[0][0]=='wait_us':cells.append(str(sum(r['B']['submit_us']<r['A']['submit_us'] for r in group))+'/'+str(len(group)))
                yield '| '+name+' | '+str(len(group))+' | '+' | '.join(cells)+' |'
    (lab/'tabelas.md').write_bytes(('\n'.join(lines())+'\n').encode())
if __name__=='__main__':make()

