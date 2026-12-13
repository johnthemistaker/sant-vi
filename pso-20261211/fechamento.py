from pathlib import Path
import json,statistics as st,math
from tabulate import names
here=Path(__file__).resolve().parent
out=['# Sant-VI | Fechamento dos PSOs','', 'A auditoria confirmou a árvore limpa em `8edf6cd`, a equivalência da parte de produção com o ensaio `654bc4e`, os 190 arquivos e a release `7d716ea01102a3b0c18fbb2cbc139498084e10a175eb3c47a3edba1613ae5329`. Ver [relatório](RELATORIO.md), [auditoria](evidence/verified.json) e [reprodução](reproduce.ps1).','', '[M] 68 pares independentes de execução sintética, 5.632 comandos por braço. Diferenças B menos A e percentuais sobre A calculados sem arredondamento prévio. Medianas por processo, exceto os percentis agrupados e o máximo de todos os pedidos. CPU acumulada inclui outras threads. DXGI usa o maior de quatro instantâneos por processo. A leitura isolada usa a própria candidata com a opção desligada e ligada.','']
data=[]
for folder,case,label in names:
 rows=[r for r in map(json.loads,(here/'evidence'/folder/'pairs.jsonl').read_text().splitlines()) if r['scenario']==case]
 out.extend([f'## {label} ({len(rows)} pares)','','| Medida | A | B | Diferença | Variação |','|---|---:|---:|---:|---:|'])
 for metric,name,u in [('wait_us','Espera, ms',1000),('submit_us','Até envio, ms',1000),('fence_us','Até fence, ms',1000),('end_us','Até flush, ms',1000),('pool95','p95 agrupado, ms',1000),('pool99','p99 agrupado, ms',1000),('worst','Pior pedido, ms',1000),('init_us','Inicialização, ms',1000),('create_us','Registro, ms',1000),('cpu_ms','CPU, ms',1),('wall_ms','Processo, ms',1),('calls','Criações',1),('driver_us','Driver, ms',1000),('front_us','FXC, ms',1000),('peakcommit','Commit, MiB',2**20),('peakws','Working set, MiB',2**20),('local','DXGI local, MiB',2**20),('shared','DXGI não local, MiB',2**20),('blob_bytes','Blobs, MiB',2**20)]:
  def get(arm):
   v=[r[arm] for r in rows];w=sorted(x for z in v for x in z['order'])
   if metric.startswith('pool'):return w[math.ceil(len(w)*int(metric[4:])/100)-1]/u
   if metric=='worst':return w[-1]/u
   if metric in ('local','shared'):return st.median(max(z[metric+str(i)] for i in range(4)) for z in v)/u
   return st.median(z[metric] for z in v)/u
  a,b=map(get,'AB')
  delta=b-a; pct=100*delta/a if a else None
  data.append(dict(folder=folder,case=case,metric=metric,a=a,b=b,delta=delta,pct=pct))
  p=f'{pct:+.2f}%' if pct is not None else '—'
  out.append(f'| {name} | {a:.3f} | {b:.3f} | {delta:+.3f} | {p} |'.replace('.',','))
 out.append('')
 if case=='driver':driver=rows
r=max(driver,key=lambda r:max(r['B']['order'])); j=r['B']['order'].index(max(r['B']['order']))
assert j==58 and r['id']==5 and r['sequence']=='BA' and r['B']['hits']==48
v=[z['B']['order'][j] for z in driver if z!=r]
out.extend(['## Pico com bytecode pronto','',f"""[M] Em [final/pairs.jsonl](evidence/final/pairs.jsonl), driver 05, ordem BA, semente 16836956, posição 59 (compute, índice 58), o pedido levou 118,823 ms em B e 26,831 ms em A. Os máximos gerais são de pares distintos, 85,386 → 118,823 ms (+33,437 ms, +39,16%). Nos outros sete B o mesmo índice ficou entre {min(v)/1000:.3f} e {max(v)/1000:.3f} ms. O pedido anterior durou 37,659 ms e o seguinte 34,195 ms. Nesse par o envio caiu de 1.941,567 para 1.109,911 ms. Mantive o pico nos cálculos.

[R] [replay.rs](src/crates/larp-gpu/src/pipeline/replay.rs#L485) prevê índices 0–47 e 64–71. O índice 58 era demanda imprevista. O cronômetro de [ready](src/crates/larp-gpu/src/pipeline/replay.rs#L575) precede SetPipelineState e Dispatch. FXC acumulado foi zero. Em B ocorreram 66 criações para 64 pedidos. Os dois trabalhos extras não têm timestamps individuais. Não é possível atribuir o excesso a sobreposição com o driver, preempção ou I/O. A recorrência por índice não foi observada. Não alterei a fila por um evento isolado.

[I] A lista de 3.117 votos inclui as dez correspondências reconstruídas em 12 criações longas na confirmação, com a própria captura no treinamento. A sobreposição histórica de 3,626 s em 3,829 s de pausas e a conta de 24,96 FPS são referências condicionais. As séries adversas não demonstraram benefício. Não há resultado de gameplay da candidata. A etapa fica congelada com fontes, controle e pacote privados, sem promoção.""" ])
(here/'FECHAMENTO.md').write_text('\n'.join(out)+'\n',encoding='utf8')
(here/'evidence/deltas.json').write_text(json.dumps(data,indent=2),encoding='utf8')
for x in data:
 if x['metric'] in ('submit_us','cpu_ms','pool99') and x['case'] in ('driver','cold','cached'):print(x)
