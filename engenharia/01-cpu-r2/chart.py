from pathlib import Path
import json
def label(v):return f'{v:.3f}'.replace('.',',')
rows=[]
for key,title in [('s3-diag','Diagnóstico'),('s3-rua','Rua')]:
 v=json.loads(Path(f'evidence/{key}-producer.json').read_text())['groups']['named']['ms_frame']
 a,b=v['busy0'],v['sameTranslation']
 rows.append(f"""<section><div><strong>{title}</strong><b>{label(v['pre'])} ms</b></div>
 <div class="track"><span style="width:{100*a/3:.5f}%">{label(a)}</span><span style="width:{100*b/3:.5f}%">{label(b)}</span></div></section>""")
Path('producao.html').write_text("""<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<style>
body{margin:0;color:var(--foreground,#20252d);font:14px/1.45 var(--font-sans,system-ui);font-variant-numeric:tabular-nums}
p{margin:4px 0 10px}header{font-size:16px;font-weight:600}small{font-size:12px;opacity:.8}
section{margin-top:12px}section>div{display:flex;justify-content:space-between;align-items:center}
.track{justify-content:flex-start;height:32px;margin:5px 0;overflow:hidden;border-radius:5px;background:var(--secondary,#eee)}
span{height:32px;line-height:32px;text-align:center;font-weight:600;color:white;font-size:13px}
span:first-child,i{background:#226398}span+span,i+i{background:#157464}
i{display:inline-block;width:11px;height:11px;border-radius:3px;margin-right:5px}
aside{display:flex;gap:4px 18px;flex-wrap:wrap;font-size:12px}aside>div+div>i{background:#157464}
footer{font-size:12px;margin-top:14px;opacity:.82}
</style><header>Tempo sem envio antes de Execute</header><p><small>Listas com ID positivo e chamada completa · ms por quadro histórico</small></p>
<aside><div><i></i>Sem tradução do lote necessário</div><div><i></i>Com tradução do lote necessário</div></aside>"""+''.join(rows)+"""<footer>Escala de 0 a 3 ms. A ausência de tradução do lote pode coincidir com outros trabalhos. Os intervalos não indicam quanto tempo seria possível recuperar.</footer></html>""",'utf8')

