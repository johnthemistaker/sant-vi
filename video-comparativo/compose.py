"""Composição editorial em três partes. Tudo em coordenadas lógicas 1920×1080."""
import functools
import math
import subprocess as sp
from PIL import Image, ImageDraw, ImageFont
from analysis_run import Run
from capture import FF
from telemetry import ROOT, check, latest, read, save

BG, CARD, LINE = '#0D1015', '#13171F', '#232A36'
INK, MUTED, WARM = '#F7F8FA', '#B3BDCC', '#F7C47A'


def fmt(v, digits=1, suffix=''):
    return '—' if v is None else f'{v:.{digits}f}'.replace('.', ',') + suffix


def gb(mb):
    return fmt(None if mb is None else mb / 1000, 2, ' GB')


def label(b):
    return (b['name'] + ' ' + b['version']).strip()


def batches(builds):
    k = math.ceil(len(builds) / 4)
    return [builds[i::k] for i in range(k)] if k > 1 else [builds]


@functools.cache
def font(size, weight):
    face = ['segoeui', 'seguisb', 'segoeuib'][weight]
    return ImageFont.truetype(f'C:/Windows/Fonts/{face}.ttf', size)


class Canvas:
    def __init__(self, cfg):
        self.s = cfg['width'] // 1920
        check(self.s in (1, 2) and cfg['width'] == self.s * 1920, 'Largura inválida')
        self.im = Image.new('RGB', self.xy(1920, 1080), BG)
        self.d = ImageDraw.Draw(self.im)

    def xy(self, *coords):
        return tuple(round(v * self.s) for v in coords)

    def rect(self, x, y, w, h, fill=CARD, edge=LINE, radius=8):
        self.d.rounded_rectangle(self.xy(x, y, x+w-1/self.s, y+h-1/self.s),
                                 radius*self.s, fill, edge, self.s)

    def line(self, x, y, x2, y2, color=LINE):
        self.d.line(self.xy(x, y, x2, y2), color, self.s)

    def measure(self, s, size, weight=0):
        return self.d.textlength(s, font=font(size*self.s, weight))/self.s

    def text(self, x, y, s, size=20, color=INK, weight=0, width=1840, align='l'):
        while size > 14 and self.measure(s, size, weight) > width:
            size -= 1
        length = self.measure(s, size, weight)
        check(length <= width, f'Texto excede {width}px: {s}')
        self.d.text(self.xy(x, y), s, color, font(size*self.s, weight), anchor=align+'m')
        return length

    def badge(self, x, y, b, width, right, zoom=False, accent=False):
        name = label(b).upper()
        right_width = 112 if zoom else self.measure(right, 19)
        size = 19
        commit = b['commit']
        cw = self.measure(commit, 18)
        room = width - cw - right_width - 32
        while size > 14 and self.measure(name, size, 2)+24 > room:
            size -= 1
        w = self.measure(name, size, 2)+24
        check(w <= room, 'Nome e versão ultrapassam o cabeçalho')
        self.rect(x,y-17,w,34,b['color'],None,4)
        self.text(x+12,y-1,name,size,'#080B10',2)
        self.text(x+w+12,y,commit,18,MUTED)
        if zoom:
            self.rect(x+width-112,y-16,112,32,BG,'#596170',4)
            self.text(x+width-56,y-1,right,17,INK,1,108,'m')
        else:
            self.text(x+width,y,right,19,WARM if accent else MUTED,align='r')


EDGE, GAP, END = 48, 24, 1872
ZOOM_Y = 292
CHAPTERS = ['Comparativo de builds', 'Qualidade de imagem', 'Resumo de desempenho']


def columns(n):
    check(1 <= n <= 4, 'Cada página deve ter de uma a quatro builds')
    width = (END-EDGE-(n-1)*GAP)//n
    return [(EDGE+i*(width+GAP),width) for i in range(n)]


def header(c,cfg,part,demo):
    hw, s = cfg['hardware'],cfg['settings']
    c.text(EDGE,44,f'{part:02d}',26,MUTED,1)
    c.line(EDGE+48,28,EDGE+48,62,'#45505F')
    left=EDGE+68
    left+=c.text(left,42,CHAPTERS[part-1],38,INK,1)+24
    if demo:
        left+=c.text(left,46,'DADOS SIMULADOS',17,WARM,1)+24
    output=s['output'].split('x')[1]+'p'
    flag=lambda key: 'ON' if s[key] else 'OFF'
    parts=[hw['cpu'],hw['gpu'],hw['ram'],output+' DLSS '+s['dlss'].replace(' K',' (K)'),
           'RT '+flag('rt'),'FG '+flag('fg')]
    c.text(END,46,'  ·  '.join(parts),20,MUTED,width=END-left,align='r')
    c.line(EDGE,88,END,88)


def timecode(seconds):
    t=round(seconds*100)
    return f'{t//6000:02d}:{(t//100)%60:02d},{t%100:02d}'


def footer(c,cfg,t,zoom=False):
    s=cfg['settings']
    c.line(EDGE,1016,END,1016)
    if zoom:
        words=['Mesmo quadro da rota','Zoom de 200% sem interpolação',s['seed_label']]
    else:
        words=['Xbox '+s['platform'],s['seed_label'],f"Stream budget {s['stream_mb']} MB",
               f"Shader heap {s['heap_mib']} MiB",'Dados sincronizados']
        x=EDGE+(END-EDGE)*t/cfg['duration']
        c.line(EDGE,1016,x,1016,MUTED)
    c.text(EDGE,1047,'   ·   '.join(words),18,MUTED,width=1430)
    c.text(END,1047,timecode(t),20,INK,2,align='r')
    c.text(END-108,1047,'Quadro' if zoom else cfg['project'],18,MUTED,align='r')


def layout(n):
    if n==4:
        return [(x,146+464*j,576,324) for j in range(2) for x,_ in columns(2)]
    if n==3:
        return [(x,152,w,333) for x,w in columns(3)]
    return [(x,152,896,504) for x in ([512] if n==1 else [48,976])]


def graph(c,x,y,w,h,rows,t,color,compact):
    # Superamostragem apenas na curva. O custo não depende da área do gameplay.
    lo=x+42
    for value in ([0,50,100] if compact else (0,25,50,75,100)):
        yy=y+h*(1-value/100)
        c.line(lo,yy,x+w,yy,'#2D3542' if value!=50 else '#3B4554')
        c.text(lo-10,yy,str(value),16 if compact else 17,MUTED,align='r')
    if not rows:
        return
    factor=c.s*2
    size=(round((w-42+12)*factor),round((h+12)*factor))
    layer=Image.new('RGBA',size)
    draw=ImageDraw.Draw(layer)
    points=[(round((6+(w-42)*(1+(u-t)/5))*factor),round((6+h*(1-min(ms,100)/100))*factor))
            for u,ms,_ in rows]
    if len(points)>1:
        draw.line(points,fill=color,width=round(2.5*factor),joint='curve')
    for j,(_,ms,_) in enumerate(rows):
        if ms>100 or j==len(points)-1:
            px,py=points[j]
            radius=(3 if ms>100 else 4)*factor
            draw.ellipse((px-radius,py-radius,px+radius,py+radius),fill=WARM if ms>100 else color)
    layer=layer.resize((size[0]//2,size[1]//2),Image.Resampling.LANCZOS)
    c.im.paste(layer,c.xy(lo-6,y-6),layer)


def texture(b,level,expanded=False):
    if b.get('pressure'):
        if level is None:
            return 'Pressão sem leitura'
        return f'Pressão {level}/4 '+('em texturas distantes' if expanded else '(dist.)')
    return b['tag']


def gameplay(runs,cfg,t,demo=False):
    c=Canvas(cfg)
    header(c,cfg,1,demo)
    n=len(runs)
    compact=n==4
    for r,(x,y,w,h) in zip(runs,layout(n)):
        b=r.b
        fps,current,trace,sensors,mem,pressure=r.values(t)
        level=pressure[0] if pressure else None
        prep=latest(r.prep,t,7)
        cpu,gpu,_=sensors or (None,None,None)
        used,budget,shared=mem or (None,None,None)
        card_w=columns(2)[0][1] if compact else w
        bottom=y+392 if compact else 996
        c.badge(x,y-(29 if compact else 32),b,card_w,texture(b,level),accent=b.get('pressure') and level)
        c.rect(x,y,card_w,bottom-y,CARD,LINE,5)
        l=x+w+20 if compact else x+24
        right=x+card_w-(20 if compact else 24)
        if compact:
            # Indicadores fixos no lado direito da imagem, curva abaixo de ambas as áreas.
            c.text(l+115,y+38,fmt(fps),52,INK,2,115,'r')
            c.text(l+125,y+45,'FPS',22,b['color'],2)
            c.text(right,y+43,f"{current.get('stutters',0)} "+("pico" if current.get("stutters")==1 else "picos"),17,MUTED,align='r')
            rows=[('1% Low',fmt(current.get('low'),1,' FPS')),('VRAM',gb(used)),
                  ('CPU / GPU',fmt(cpu,0,'%')+' / '+fmt(gpu,0,'%')),('CPU Prep',fmt(prep[0] if prep else None,1,' ms'))]
            for j,(key,value) in enumerate(rows):
                cy=y+94+39*j
                c.line(l,cy-19,right,cy-19)
                c.text(l,cy,key,19,MUTED)
                c.text(right,cy,value,19,INK,2,align='r')
            c.text(l,y+252,'Orçamento '+gb(budget)+'  ·  Compart. '+gb(shared),17,MUTED,width=right-l)
            c.text(l,y+297,'Frametime (ms)',19,INK,1)
            c.text(right,y+297,'5 s',18,MUTED,align='r')
            graph(c,x+16,y+h+10,card_w-36,44,trace,t,b['color'],True)
            continue
        top=y+h
        c.text(l+146,top+51,fmt(fps),68,INK,2,146,'r')
        c.text(l+159,top+60,'FPS',26,b['color'],2)
        c.text(right,top+35,'1% Low',20,MUTED,align='r')
        c.text(right,top+71,fmt(current.get('low'),1,' FPS'),29,INK,2,align='r')
        rows=[('VRAM',gb(used)),('CPU / GPU',fmt(cpu,0,'%')+' / '+fmt(gpu,0,'%')),
              ('CPU Prep',fmt(prep[0] if prep else None,1,' ms'))]
        step=45 if n==3 else 35
        for j,(key,value) in enumerate(rows):
            cy=top+126+j*step
            c.line(l,cy-step/2,right,cy-step/2)
            c.text(l,cy,key,21,MUTED)
            if j==0:
                c.text(right-116,cy,'Limite '+gb(budget)+'  ·  Compart. '+gb(shared),17,MUTED,width=right-l-195,align='r')
            c.text(right,cy,value,22,INK,2,align='r')
        gy=top+(276 if n==3 else 236)
        c.text(l,gy,'Frametime (ms)',21,INK,1)
        peaks=current.get('stutters',0)
        c.text(right,gy,f"5 s    ·    {peaks} "+('pico na rota' if peaks==1 else 'picos na rota'),18,MUTED,align='r')
        graph(c,l,gy+38,right-l,bottom-gy-66,trace,t,b['color'],n!=3)
    footer(c,cfg,t)
    return c.im


def roi(cfg, n):
    # O tamanho físico de saída é exatamente duas vezes o recorte de origem.
    cx, cy = cfg['zoom']['center']
    w = min(592, columns(n)[0][1])
    h = 532
    scale = cfg['width']//1920
    rw, rh = w*scale//2, h*scale//2
    x, y = cx-rw//2, cy-rh//2
    check(all(isinstance(v,int) for v in (x,y,cx,cy)) and x>=0 and y>=0 and
          x+rw<=1920 and y+rh<=1080, 'Centro de zoom fora dos limites para este layout')
    return x, y, x+rw, y+rh


def zoom_time(cfg):
    i = round(cfg['zoom']['at_s'] * cfg['fps'])
    check(0 <= i < cfg['duration']*cfg['fps'], 'Zoom fora da tomada')
    return i


def zoom_page(runs,cfg,frames,demo=False):
    c=Canvas(cfg)
    header(c,cfg,2,demo)
    z=cfg['zoom']
    t=zoom_time(cfg)/cfg['fps']
    box=roi(cfg,len(runs))
    check(len(frames)==len(runs) and all(im.size==(1920,1080) for im in frames),
          'O zoom requer o frame 1920×1080 original de cada tomada')
    x0,y0,x1,y1=box
    tx,ty=END-224,102
    c.text(EDGE,143,z['subject'],32,INK,1,width=1140)
    c.text(EDGE,189,z['description'],22,MUTED,width=1140)
    c.text(tx-24,143,'Área de captura',21,INK,1,align='r')
    c.text(tx-24,178,f'{x1-x0} × {y1-y0} px',19,MUTED,align='r')
    c.im.paste(frames[0].resize(c.xy(224,126),Image.Resampling.LANCZOS),c.xy(tx,ty))
    for pad,col in [(1,'black'),(0,'white')]:
        c.d.rectangle(c.xy(tx+x0*224/1920-pad,ty+y0*126/1080-pad,
                           tx+x1*224/1920+pad,ty+y1*126/1080+pad),
                      outline=col,width=2*c.s)
    for (x,w),r,frame in zip(columns(len(runs)),runs,frames):
        b=r.b
        c.badge(x,260,b,w,'ZOOM 200%',zoom=True)
        crop=frame.crop(box)
        tile=crop.resize((crop.width*2,crop.height*2),Image.Resampling.NEAREST)
        c.im.paste(tile,(round((x+w/2)*c.s)-crop.width,ZOOM_Y*c.s))
        current=latest(r.level,t,math.inf)
        level=current[0] if current else None
        mem=latest(r.mem,t,12)
        status=texture(b,level,True)
        c.text(x,860,status,26,WARM if b.get('pressure') and level else INK,1,w)
        detail=b['detail']
        if b.get('pressure') and not level:
            detail='Nível de redução sem registro' if level is None else 'Sem redução registrada neste quadro'
        facts=[b['pool'],detail,'VRAM local  '+gb(mem[0] if mem else None)]
        for j,item in enumerate(facts):
            cy=904+j*36
            c.rect(x,cy-2,5,5,b['color'],None,2)
            c.text(x+18,cy,item,21,MUTED if j<2 else INK,width=w-20)
    footer(c,cfg,t,True)
    return c.im


def conclusion(runs):
    top, last = runs[0], runs[-1]
    names = [r.b['name'] for r in runs if fmt(r.result['fps']) == fmt(top.result['fps'])]
    if len(names)>1:
        text = 'Empate na precisão exibida entre '+' e '.join(names)+f" ({fmt(top.result['fps'])} FPS)."
    elif len(runs)>1:
        delta = (top.result['fps']/last.result['fps']-1)*100
        text = f"{names[0]} registra {fmt(top.result['fps'])} FPS, {fmt(delta)}% acima de {last.b['name']} neste trecho."
    else:
        text = f"{names[0]} registra {fmt(top.result['fps'])} FPS neste trecho."
    notes = []
    for r in runs:
        if not r.b.get('pressure'):
            continue
        peak = r.result['pressure_peak']
        name = r.b['name']
        if peak is None:
            notes.append(f"{name} não registrou o nível de pressão nas texturas distantes.")
        elif peak:
            notes.append(f"{name} reduziu o detalhe das texturas distantes. A pressão de streaming chegou a {peak}/4.")
        else:
            notes.append(f"{name} manteve o nível de pressão em 0/4 neste trecho.")
    return text, ' '.join(notes)


def summary(runs,cfg,demo=False):
    c=Canvas(cfg)
    header(c,cfg,3,demo)
    ranked=sorted(runs,key=lambda r:-r.result['fps'])
    n=len(ranked)
    c.text(EDGE,140,'Taxa de quadros',28,INK,1)
    c.text(EDGE+237,143,'FPS  ·  maior é melhor',20,MUTED)
    for x,field,title in [(1504,'color','FPS médio'),(1720,'low_color','1% Low')]:
        for j,r in enumerate(ranked):
            c.rect(x+j*10,134,10,18,r.b[field],None,0)
        c.text(x+n*10+12,142,title,20,INK,1)
    high=max(r.result['fps'] for r in ranked)
    step=5 if high<=42 else 10 if high<=90 else 20
    axis=step*math.ceil(high/step)
    start,end,y0,y1=320,END-96,188,630
    for tick in range(0,axis+1,step):
        x=start+(end-start)*tick/axis
        if tick==0:
            c.line(x,y0,x,y1,'#4A5363')
        else:
            for y in range(y0,y1,10):
                c.line(x,y,x,y+5,'#303946')
        c.text(x,y1+28,str(tick),20,MUTED,align='m')
    c.text(END,y1+28,'FPS',18,MUTED,align='r')
    pitch=(y1-y0)/n
    bh=min(48,int((pitch-28)/2))
    for i,r in enumerate(ranked):
        b,z=r.b,r.result
        y=round(y0+pitch*(i+.5))
        c.text(EDGE,y-15,label(b),25,INK,1,start-EDGE-20)
        c.text(EDGE,y+20,b['commit'],19,MUTED)
        for key,col,yy in [('fps','color',y-bh-3),('low','low_color',y+3)]:
            width=(end-start)*z[key]/axis
            c.rect(start,yy,width,bh,b[col],None,4)
            c.rect(start,yy,min(width,8),bh,b[col],None,0)
            c.text(start+width+14,yy+bh/2,fmt(z[key]),26 if key=='fps' else 23,
                   INK if key=='fps' else MUTED,2 if key=='fps' else 1,width=80)
    for r,(x,w) in zip(ranked,columns(n)):
        b,z=r.b,r.result
        c.rect(x,694,w,198)
        c.rect(x+20,714,6,24,b['color'],None,2)
        c.text(x+38,725,label(b),23,INK,1,w-60)
        c.line(x+20,753,x+w-20,753)
        size=19 if n==4 else 21
        for j,(k,v,k2,v2) in enumerate([
                ('FPS médio',fmt(z['fps']),'1% Low',fmt(z['low'])),
                ('Frametime',fmt(1000/z['fps'],1,' ms'),'VRAM máx.',gb(z['local_peak_MB']))]):
            yy=781+36*j
            c.text(x+20,yy,k,size,MUTED)
            c.text(x+w*.45,yy,v,size,INK,2,align='r')
            c.text(x+w*.515,yy,k2,size,MUTED)
            c.text(x+w-20,yy,v2,size,INK,2,align='r')
        c.text(x+20,862,b['note'],19,MUTED,width=w-40)
    first,second=conclusion(ranked)
    c.rect(EDGE,916,END-EDGE,126)
    c.text(EDGE+24,978,'Conclusão técnica',23,INK,1)
    c.line(EDGE+244,940,EDGE+244,1018,'#394350')
    c.text(EDGE+272,956 if second else 978,first,23,INK,1,width=1500)
    if second:
        c.text(EDGE+272,1000,second,21,MUTED,width=1500)
    return c.im


def timeline(r, rate):
    return f'setpts=PTS-{r.pts}/1000/TB,fps={rate}:start_time=0,setsar=1'


def source_frame(r,rate,index):
    # Mesmo filtro temporal do vídeo, antes da redução para o mosaico.
    vf = timeline(r,rate)+f',trim=start_frame={index}:end_frame={index+1}'
    data=sp.check_output([FF,'-v','error','-xerror','-nostdin','-copyts','-threads','1',
        '-i',str(r.video),'-filter_threads','1','-vf',vf,'-frames:v','1','-an',
        '-pix_fmt','rgb24','-threads','1','-f','rawvideo','-'])
    check(len(data)==1920*1080*3,'Frame de referência ausente ou com tamanho incorreto')
    return Image.frombytes('RGB',(1920,1080),data)


def stills(runs,cfg,demo):
    index = zoom_time(cfg)
    frames = [source_frame(r,cfg['fps'],index) for r in runs]
    live = gameplay(runs,cfg,index/cfg['fps'],demo)
    s = cfg['width']//1920
    for frame,(x,y,w,h) in zip(frames,layout(len(runs))):
        live.paste(frame.resize((w*s,h*s),Image.Resampling.LANCZOS),(x*s,y*s))
    return live,zoom_page(runs,cfg,frames,demo),summary(runs,cfg,demo)


def render(runs,cfg,out,demo=False,preview=None):
    duration,rate=cfg['duration'],cfg['fps']
    w=cfg['width']
    check(not out.exists(),'Saída já existe')
    check(all(v>0 and isinstance(v,int) for v in (duration,rate,cfg['zoom']['seconds'],cfg['summary_seconds'])),
          'Use FPS e durações inteiras positivas')
    scale=w//1920
    for r in runs:
        r.prepare()
    live,zoom,results=stills(runs,cfg,demo)
    if preview:
        for name,im in zip(('live','zoom','numbers'),(live,zoom,results)):
            im.save(preview/f'{name}-{len(runs)}.png',compress_level=3)
    cmd=[FF,'-hide_banner','-loglevel','error','-xerror','-n','-copyts','-f','rawvideo',
         '-pix_fmt','rgb24','-s',f'{w}x{w*9//16}','-r',str(rate),'-i','pipe:0']
    filters=['[0:v]scale=iw:ih:out_color_matrix=bt709:out_range=tv,format=yuv420p[base]']
    last='base'
    for i,(r,(x,y,width,height)) in enumerate(zip(runs,layout(len(runs))),1):
        cmd+=['-threads','1' if demo else '2','-i',str(r.video)]
        cut=f'[{i}:v]'+timeline(r,rate)+f',trim=end_frame={duration*rate}'
        filters.append(cut+f',scale={width*scale}:{height*scale}:flags=lanczos[v{i}]')
        filters.append(f'[{last}][v{i}]overlay={x*scale}:{y*scale}:eof_action=pass:repeatlast=0:enable=lt(n\\,{duration*rate})[o{i}]')
        last=f'o{i}'
    cmd+=['-filter_complex_threads','1' if demo else '3','-filter_complex',';'.join(filters),
          '-map',f'[{last}]','-an','-c:v','libx264','-crf','18' if demo else '16',
          '-preset','ultrafast' if demo else 'fast','-threads','2' if demo else '8',
          '-color_range','tv','-colorspace','bt709','-color_trc','bt709',
          '-color_primaries','bt709','-movflags','+faststart',str(out)]
    with sp.Popen(cmd,stdin=sp.PIPE) as p:
        for k in range(duration*rate):
            p.stdin.write(gameplay(runs,cfg,k/rate,demo).tobytes())
        for im,seconds in [(zoom,cfg['zoom']['seconds']),(results,cfg['summary_seconds'])]:
            buf=im.tobytes()
            for _ in range(seconds*rate):
                p.stdin.write(buf)
        p.stdin.close()
        check(p.wait()==0,'Falha FFmpeg')


def main():
    cfg=read(ROOT/'builds.json')
    check(len({b['id'] for b in cfg['builds']})==len(cfg['builds'])>0,'IDs duplicados ou vazios')
    for i,group in enumerate(batches(cfg['builds']),1):
        check(all(b['commit']!='pendente' for b in group),'Confirme os metadados da build')
        runs=[Run(b,cfg['duration'],ROOT/'runs'/b['id']/b['run'],True) for b in group]
        out=ROOT/'exports'/f'company-cars-{i:02}.mp4'
        preview=out.with_suffix('')
        preview.mkdir(exist_ok=True)
        render(runs,cfg,out,preview=preview)
        save(out.with_suffix('.json'),dict(config=cfg,zoom_frame=zoom_time(cfg),crop=roi(cfg,len(runs)),
             results={r.b['id']:r.result for r in runs}))


if __name__=='__main__':
    main()

