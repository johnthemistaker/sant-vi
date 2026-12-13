from pathlib import Path
import json
rows=json.loads(Path('evidence/routes.json').read_text())
name={'sant-control-rua':'30 · controle','s3-diag':'30 · inicial¹','s3-rua':'30 · ampliado¹','s3-rua2':'30 · normal','s3-confirm40':'40 · plano final'}
rows=[v for v in rows if v['label']=='comum']
def br(x):return ('%.2f'%x).replace('.',',')
html="""<!doctype html><html lang="pt-BR"><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1"><style>
body{margin:0;font:14px/1.45 var(--font-sans,system-ui);color:var(--foreground,inherit)}h3{font-size:15px;margin:0 0 10px}small{display:block;font-size:12px;color:var(--muted-foreground,inherit);margin:8px 0}section{margin:0 0 15px}.r{display:grid;grid-template-columns:136px 1fr 76px;gap:8px;align-items:center;min-height:27px;font-size:13px;font-variant-numeric:tabular-nums}.b{height:11px;background:var(--secondary,#9992);border-radius:3px;overflow:hidden}.b i{display:block;height:11px}b{text-align:right;font-weight:600} @media(max-width:430px){.r{grid-template-columns:118px 1fr 68px;gap:5px;font-size:12px}}
</style><body>"""
for key,title,unit in [('fps','FPS efetivo · do prédio residencial à saída do viaduto',''),('p99','Tempo de quadro no percentil 99',' ms'),('gt100','Pausas acima de 100 ms','')]:
 cap=30 if key=='fps' else max(1,max(v[key] for v in rows))
 html+='<section><h3>'+title+'</h3>'
 for i,d in enumerate(rows):
  x=d[key]
  color=['var(--chart-2,#c57633)','var(--chart-3,#647bb6)','var(--chart-3,#647bb6)','var(--chart-3,#647bb6)','var(--chart-1,#139784)'][i]
  html+=f'<div class="r"><span>{name[d["session"]]}</span><div class="b"><i style="width:{100*x/cap:.2f}%;background:{color}"></i></div><b>{br(x) if key!="gt100" else x}{unit}</b></div>'
 html+='</section>'
html+='<small>Os números à esquerda indicam o limite em FPS. O controle é a Fase 2.5. As passagens ¹ e a final usam a Timeline V2. O percurso varia com o trânsito e o cache. O plano final já conhecia a rota. Todas as pausas entram na média.</small></body></html>'
Path('evidence/comparacao.html').write_text(html,encoding='utf8')

