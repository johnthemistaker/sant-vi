import json
from pathlib import Path
base=Path(__file__).parent
d=json.loads((base/'evidence/run-Pairs-20261211-185226-701/pairs.json').read_text())
s=json.loads((base/'evidence/results.json').read_text())
def num(x,n=2):return f"{x:,.{n}f}".replace(',','_').replace('.',',').replace('_','.')
rows=[]
for r in d:
 a,b=[r[arm]['fence_us']/1000 for arm in 'AB']
 rows.append(f'<div class="row"><span>{r["id"]+1} · {r["order"]}</span><div><i style="width:{100*a/5.4:.2f}%"></i><i class="b" style="width:{100*b/5.4:.2f}%"></i></div><strong>{num(a)}</strong><strong class="f">{num(b)}</strong></div>')
html='''<!DOCTYPE html><html lang="pt-BR"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><style>
:root{--a:var(--chart-2,#5185c8);--b:var(--chart-1,#1c9c81);font-family:var(--font-sans,system-ui);color:var(--foreground,#23282e)}
body{margin:0;font-size:13px;font-variant-numeric:tabular-nums}
header{display:flex;align-items:baseline;justify-content:space-between;flex-wrap:wrap;gap:6px;margin-bottom:12px}b{font-weight:650;font-size:15px}
small{font-size:12px;color:var(--muted-foreground,#7c8591)}
.row{display:grid;grid-template-columns:58px 1fr 50px 50px;gap:8px;align-items:center;height:27px}.row>div{display:flex;flex-direction:column;gap:3px}.row strong{text-align:right;font-weight:540}.legend{display:flex;gap:20px;align-items:center;margin-bottom:8px}.legend span{display:flex;gap:6px;align-items:center}
i{background:var(--a);display:block;height:6px;border-radius:1px}
i.b{background:var(--b)}.legend i{height:9px;width:9px}
.foot{margin-top:9px;padding-top:10px;border-top:1px solid var(--border,#9e9e9e66);line-height:1.5}
@media(max-width:420px){.row{grid-template-columns:46px 1fr 37px 37px;gap:5px}body{font-size:12px}}
</style><header><b>Tempo até a conclusão na GPU</b><small>Ensaio sintético · ms por lista</small></header>
<div class="legend"><span><i></i>A · Controle</span><span><i class="b"></i>B · Candidata</span></div>'''+''.join(rows)+'''<div class="foot"><small>Cada ponto é a mediana de 18 passagens no processo. AB e BA indicam a ordem de execução. O intervalo inclui a preparação na CPU, o envio, a cópia de leitura e a espera pela fence.</small></div></html>'''
(base/'comparativo.html').write_text(html,encoding='utf8')

