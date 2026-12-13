"""Aggregate matched r11 captures, retaining run-level estimates and limitations."""
import csv, json, pathlib, re, statistics as st, subprocess, sys
from math import sqrt
from PIL import Image, ImageOps, ImageFilter, ImageStat

root=pathlib.Path(sys.argv[1])
out=pathlib.Path(sys.argv[2])
labels=sys.argv[3:] or ['r11-a1','r11-b1','r11-b2','r11-a2']
prefix='r11-curto' if all(tag.endswith('-curto') for tag in labels) else 'r11-ab'
roles={tag:('A' if '-a' in tag else 'B') for tag in labels}
def scene(path):
    with Image.open(path) as im:
        gray=ImageOps.grayscale(im).resize((240,135))
        luminance=ImageStat.Stat(gray)
        assert 15< luminance.mean[0] <245 and luminance.stddev[0]>10, f'invalid capture {path}'
        # The power pole, tower and right skyline occupy this fixed region in r11.
        view=gray.crop((105,12,224,61)).filter(ImageFilter.FIND_EDGES)
        return list(view.getdata())
def corr(a,b):
    ma,mb=st.mean(a),st.mean(b)
    da=[x-ma for x in a];db=[x-mb for x in b]
    return sum(x*y for x,y in zip(da,db))/sqrt(sum(x*x for x in da)*sum(y*y for y in db))
results={}
skylines={}
for tag in labels:
    p=sorted(root.glob(f'*-{tag}'))[-1]
    ident=json.loads((p/'config.json').read_text(encoding='utf-8-sig'))
    env=ident['environment']
    assert env['LARP_UPSCALER']=='dlss' and env['LARP_RESOLUTION']=='1920x1080'
    assert env['LARP_DLSS_PRESET']=='K' and env['LARP_FRAME_GENERATION']=='off' and env['LARP_WAIT_PIPELINES']=='1'
    assert env['LARP_TITLE_PRESENT_RAW']=='1' and 'data-modelo-70pct' in ident['data_seed']
    raw=(p/'play.err').read_text(encoding='utf-8',errors='replace')
    raw=re.sub(r'\x1b\[[0-?]*[ -/]*[@-~]','',raw)
    assert re.search(r'DLSS: feature made render=1280x720 output=1920x1080 .*preset="K"',raw), p
    text=subprocess.check_output([sys.executable,str(out/'resumir-jogo.py'),str(p),
        '--json',str(out/f'{tag}.json'),'--csv',str(out/f'{tag}.csv'),
        '--intervals',str(out/f'{tag}-intervalos.csv')],text=True)
    value=json.loads(text)
    f0=scene(p/'camera.png');f1=scene(p/'camera-fim.png')
    skylines[tag]=f0
    marks=(p/'marcos.log').read_text(encoding='utf-8-sig')
    assert 'ETW iniciado' in marks or 'amostra nativa do título iniciou' in marks
    workload=value['frames']
    valid_amount=len(workload)>=(2 if tag.endswith('-curto') else 4) and all(f['draws']>=5000 for f in workload)
    results[tag]=dict(arm=roles[tag],run=str(p),**value['title_intervals'],boot=value['boot_to_input_s'],
                      draws=value['draws']['median'],prep=value['prep']['median'],
                      drops=sum(f['drops'] for f in workload),matches_skyline=round(corr(f0,f1),4),
                      enough_dense=valid_amount,pso_union_s=value['pso_union_s'])
first=skylines[labels[0]]
for tag,values in results.items():
    values['matches_ref_skyline']=round(corr(first,skylines[tag]),4)
keys=('fps','p95_ms','p99_ms','one_pct_low_fps','prep','draws','boot')
summary={arm:{k:dict(median=st.median(vals),min=min(vals),max=max(vals)) for k in keys
    if (vals:=[row[k] for row in results.values() if row['arm']==arm])} for arm in ['A','B']}
with (out/f'{prefix}-resumo.csv').open('w',encoding='utf-8',newline='') as f:
    writer=csv.DictWriter(f,fieldnames=['tag',*next(iter(results.values()))])
    writer.writeheader()
    writer.writerows(dict(tag=k,**v) for k,v in results.items())
text=json.dumps(dict(runs=results,summary=summary),indent=2)
(out/f'{prefix}-resumo.json').write_text(text+'\n',encoding='utf-8')
print(text)

