from pacote import lab,ev
import csv
rows={r['serie']:r for r in csv.DictReader((ev/'pares.csv').open(encoding='utf-8-sig'),delimiter=';')}
def fmt(v):
    return f'{v:,.1f}'.replace(',','_').replace('.',',').replace('_','.')
parts=[]
for k,label in [('late','Entrada tardia no 3D'),('cached','Blobs já disponíveis'),('writeonly','Gravação sem retenção')]:
    row=rows[k+'/submit_us']
    a,b=[float(row['mediana_'+x])/1000 for x in 'AB']
    parts.append(f'<div class="name"><strong>{label}</strong><span>{row["B_menor"]}/6 pares com redução</span></div>')
    for code,value in [('A',a),('B',b)]:
        parts.append(f'<div class="bar {code}"><b>{code}</b><div><i style="width:{100*value/1800:.3f}%"></i></div><output>{fmt(value)} ms</output></div>')
html='''<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Tempo de envio de PSOs</title><style>
*{box-sizing:border-box}body{margin:0;font-family:var(--font-sans,system-ui);color:var(--foreground,CanvasText);font-size:14px}
p{margin:0;line-height:1.45}.intro{font-weight:600}.muted,.name span{font-size:12px;color:var(--muted-foreground,GrayText)}
.name{display:flex;align-items:baseline;justify-content:space-between;gap:0 8px;flex-wrap:wrap;margin:13px 0 3px}
.name strong{font-weight:550;font-size:13px}.bar{display:grid;grid-template-columns:14px 1fr 82px;gap:6px;align-items:center;height:19px;font-size:12px}
.bar>div{background:var(--secondary,ButtonFace);height:10px;border-radius:3px}.bar i{display:block;height:10px;border-radius:3px;background:currentColor}
.A b,.A i{color:var(--chart-4,slategray)}.B b,.B i{color:var(--chart-2,teal)}
output{text-align:right;font-variant-numeric:tabular-nums}.foot{margin-top:10px}
</style><body><main><p class="intro">PSOs em D3D12 · Tempo mediano até o envio</p>
<p class="muted">Ensaio sintético na RTX 5060 Ti. A usa a política anterior e B usa o catálogo.</p>'''+''.join(parts)+'''<p class="muted foot">Cada cenário tem seis pares em ordem alternada. A terceira série desativa a retenção em B. O tempo inclui a espera programada do ensaio.</p></main></body></html>'''
(lab/'psos.html').write_text(html,encoding='utf8')
