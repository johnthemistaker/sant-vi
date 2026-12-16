"""Composição editorial em três partes. Tudo em coordenadas lógicas 1920×1080."""
import functools
import math
import subprocess as sp
from PIL import Image, ImageDraw, ImageFont
from analysis_run import Run
from capture import FF
from telemetry import ROOT, check, latest, read, save

BG, CARD, LINE = '#0D1015', '#13171F', '#232A36'
INK, MUTED, WARM = '#F7F8FA', '#A4ADBC', '#F7C47A'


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
        size = 19
        room = width - 100 - (132 if zoom else self.measure(right, 18)) - 38
        while size > 14 and self.measure(name, size, 2)+26 > room:
            size -= 1
        w = self.measure(name, size, 2)+26
        self.rect(x, y-17, w, 34, b['color'], None, 4)
        self.text(x+13, y-1, name, size, '#FFFFFF' if b['color'].upper()=='#EF4444' else '#091019', 2)
        end = x+w+16
        self.text(end, y, b['commit'], 18, MUTED, width=90)
        if zoom:
            self.rect(x+width-122, y-14, 122, 28, CARD, MUTED, 5)
            self.text(x+width-61, y-1, right, 16, INK, 1, 116, 'm')
        else:
            self.text(x+width, y, right, 18, WARM if accent else MUTED,
                      width=x+width-end-100, align='r')


def header(c, cfg, title, demo, zoom=False, margin=40):
    hw, s = cfg['hardware'], cfg['settings']
    flag = lambda k: 'ON' if s[k] else 'OFF'
    specs = [hw['cpu'], hw['gpu']]
    if zoom:
        specs += ['Comparativo de texturas (zoom 200%)']
    else:
        specs += [hw['ram'], s['output'].split('x')[1]+'p DLSS '+s['dlss'].replace(' K',' (K)'),
                  'RT '+flag('rt'), 'FG '+flag('fg')]
    left = margin + c.text(margin, 42, title, 34, INK, 2) + 26
    if demo:
        left += c.text(left, 44, 'PRÉVIA  ·  DADOS SIMULADOS', 16, WARM, 1) + 24
    c.text(1920-margin, 44, '  ·  '.join(specs), 19, MUTED, width=1920-margin-left, align='r')
    c.line(margin, 86, 1920-margin, 86)


def footer(c, text):
    c.line(40, 1022, 1880, 1022)
    c.text(960, 1050, text, 17, MUTED, align='m')


def layout(n):
    if n == 3:
        return [(40+624*i, 156, 592, 333) for i in range(n)]
    if n == 4:
        return [(40+932*(i%2), 144+464*(i//2), 544, 306) for i in range(4)]
    w = 896 if n == 2 else 896
    return [((40+944*i) if n == 2 else 512, 156, w, w*9//16) for i in range(n)]


def graph(c, x, y, w, h, rows, t, color, compact):
    lo = x + 36
    for value in ([0, 50, 100] if compact else range(0, 101, 20)):
        yy = y + h*(1-value/100)
        c.line(lo, yy, x+w, yy)
        c.text(lo-9, yy, str(value), 15 if compact else 16, MUTED, align='r')
    points = []
    for u, ms, _ in rows:
        px = x+w+(u-t)*(w-36)/5
        py = y+h*(1-min(ms,100)/100)
        points.append(c.xy(px, py))
        if ms > 100:
            c.d.ellipse(c.xy(px-3, py-3, px+3, py+3), fill=WARM)
    if len(points) > 1:
        c.d.line(points, fill=color, width=2*c.s, joint='curve')


def texture(b, level, expanded=False):
    if b.get('pressure'):
        if level is None:
            return 'Pressão sem leitura'
        return f'Pressão {level}/4 ' + ('(distantes)' if expanded else '(dist.)')
    return b['tag']


def gameplay(runs, cfg, t, demo=False):
    c = Canvas(cfg)
    header(c, cfg, 'Comparativo de Builds · Parte 1', demo)
    n = len(runs)
    for r, (x,y,w,h) in zip(runs, layout(n)):
        b = r.b
        fps, current, trace, sensors, mem, pressure = r.values(t)
        level = pressure[0] if pressure else None
        prep = latest(r.prep, t, 7)
        cpu, gpu, _ = sensors or (None, None, None)
        used, budget, shared = mem or (None, None, None)
        compact = n == 4
        card_w = 908 if compact else w
        bottom = y+390 if compact else 998
        c.badge(x, y-(28 if compact else 34), b, card_w, texture(b, level),
                accent=b.get('pressure') and level)
        c.rect(x-1, y-1, card_w+2, bottom-y+2)
        left, right = x+(w+18 if compact else 20), x+card_w-20
        top = y+34 if compact else y+h+45
        num = c.text(left, top, fmt(fps), 43 if compact else 52, INK, 2)
        c.text(left+num+12, top+7, 'FPS', 23 if compact else 26, b['color'], 2)
        c.text(right, top+7, 'Picos  '+str(current.get('stutters',0)), 16, MUTED, align='r')
        metrics = [('1% Low', fmt(current.get('low'),1,' FPS')),
                   ('VRAM', gb(used)),
                   ('CPU / GPU', fmt(cpu,0,'%')+' / '+fmt(gpu,0,'%')),
                   ('CPU Prep', fmt(prep[0] if prep else None,1,' ms'))]
        step = 43 if n in (3,4) else 33
        first = top+(57 if compact else 63)
        for j,(k,v) in enumerate(metrics):
            yy = first+j*step
            c.text(left, yy, k, 20, MUTED)
            c.text(right, yy, v, 20, INK, 1, align='r')
            if j < 3:
                c.line(left, yy+step/2, right, yy+step/2)
        memory = f'Orçamento {gb(budget)}  ·  Compart. {gb(shared)}'
        if compact:
            c.text(left, top+224, memory, 16, MUTED, width=right-left)
            c.text(left, top+259, 'Frametime (ms)    /    5 s', 17, INK, 1)
            graph(c, x+18, y+h+12, card_w-38, 56, trace, t, b['color'], True)
        else:
            gy = first+step*3+54
            if n <= 2:
                gy = first+step*3+38
            c.text(left, gy, 'Frametime (ms)', 19, INK, 1)
            c.text(right, gy, memory, 16, MUTED, align='r')
            graph(c, left, gy+31, right-left, max(30,bottom-gy-56), trace, t, b['color'], n != 3)
    s = cfg['settings']
    footer(c, f"Xbox {s['platform']}  ·  {s['seed_label']}  ·  Stream budget {s['stream_mb']} MB  ·  Shader heap {s['heap_mib']} MiB  ·  Dados sincronizados")
    return c.im

def columns(n):
    gap = 24
    w = (1840-(n-1)*gap)//n
    return [(40+i*(w+gap), w) for i in range(n)]


def roi(cfg, n):
    # O tamanho físico de saída é exatamente duas vezes o recorte de origem.
    cx, cy = cfg['zoom']['center']
    w = min(592, columns(n)[0][1]-4)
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


def zoom_page(runs, cfg, frames, demo=False):
    c = Canvas(cfg)
    z = cfg['zoom']
    t = zoom_time(cfg)/cfg['fps']
    header(c, cfg, 'Qualidade de Imagem · Zoom em Detalhes', demo, True)
    c.text(40, 165, z['description']+' (zoom 200%)', 22, MUTED, width=1280)
    c.text(1676, 149, 'Área de captura', 19, MUTED, align='r')
    c.text(1676, 177, z['subject'], 19, INK, width=300, align='r')
    box = roi(cfg, len(runs))
    check(len(frames)==len(runs) and all(im.size==(1920,1080) for im in frames),
          'O zoom requer o frame 1920×1080 original de cada tomada')
    tx, ty = 1688, 110
    c.im.paste(frames[0].resize(c.xy(192,108), Image.Resampling.LANCZOS), c.xy(tx,ty))
    c.rect(tx-1, ty-1, 194, 110, None, MUTED, 2)
    x0,y0,x1,y1 = box
    for pad,col in [(1,'black'),(0,'white')]:
        c.d.rectangle(c.xy(tx+x0/10-pad,ty+y0/10-pad,tx+x1/10+pad,ty+y1/10+pad),
                      outline=col,width=2*c.s)
    for (x,w),r,frame in zip(columns(len(runs)),runs,frames):
        b = r.b
        c.rect(x, 242, w, 600)
        c.badge(x+14, 275, b, w-28, 'ZOOM 200%', zoom=True)
        crop = frame.crop(box)
        tile = crop.resize((crop.width*2, crop.height*2), Image.Resampling.NEAREST)
        c.im.paste(tile, (round((x+w/2)*c.s)-crop.width, 308*c.s))
        current = latest(r.level,t,math.inf)
        level = current[0] if current else None
        mem = latest(r.mem,t,12)
        status = texture(b,level,True)
        if not status.startswith('Texturas'):
            status = 'Texturas · '+status
        c.text(x, 876, status, 25, WARM if b.get('pressure') and level else INK, 1, w)
        detail = b['detail']
        if b.get('pressure') and not level:
            detail = 'Nível de redução sem registro' if level is None else 'Sem redução registrada neste quadro'
        for i, item in enumerate([b['pool'],detail,'VRAM local na amostra  ·  '+gb(mem[0] if mem else None)]):
            c.text(x+6, 918+i*33, '•  '+item, 20, INK, width=w-10)
    footer(c, f"Quadro em {fmt(t,2)} s  ·  Mesmo recorte em todas as builds  ·  Zoom digital de 200% sem interpolação")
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
        b = r.b
        note = b['note']
        if b.get('pressure'):
            peak = r.result['pressure_peak']
            note += ', '+(f'pressão máxima {peak}/4 em texturas distantes' if peak is not None else 'pressão sem registro')
        notes.append(f"{b['name']} ({note})")
    return text, '  ·  '.join(notes)


def summary(runs,cfg,demo=False):
    c = Canvas(cfg)
    header(c, cfg, 'Resumo Geral de Desempenho', demo)
    ranked = sorted(runs, key=lambda r: -r.result['fps'])
    n = len(runs)
    c.text(40, 143, 'Desempenho geral — Taxa de quadros (FPS) · Maior é melhor', 25, INK, 2)
    for x,field,title in [(1512,'color','FPS Médio'),(1722,'low_color','1% Low')]:
        for j,r in enumerate(ranked):
            c.rect(x+j*9,135,9,18,r.b[field],None,0)
        c.text(x+n*9+12,143,title,19,MUTED)
    axis = 5 * math.ceil(max(r.result['fps'] for r in runs)*1.09/5)
    step = 5 if axis <= 45 else 10 if axis <= 100 else 20
    axis = math.ceil(axis/step)*step
    a, end, y0, y1 = 304, 1846, 198, 648
    for tick in range(0,axis+1,step):
        x = a + (end-a)*tick/axis
        if tick == 0:
            c.line(x,y0,x,y1)
        else:
            for y in range(y0,y1,10):
                c.line(x,y,x,y+5)
        c.text(x,y1+24,str(tick),18,MUTED,align='m')
    c.text(end+16,y1+50,'FPS',16,MUTED,align='r')
    pitch = (y1-y0)/n
    bh = min(50, int((pitch-30)/2))
    for i,r in enumerate(ranked):
        b,z = r.b,r.result
        y = round(y0+pitch*(i+.5))
        c.text(40,y-14,label(b),24,INK,2,a-54)
        c.text(40,y+18,b['commit'],18,MUTED)
        for key,col,yy in [('fps','color',y-bh-2),('low','low_color',y+2)]:
            w = (end-a)*z[key]/axis
            c.rect(a,yy,w,bh,b[col],None,6)
            c.rect(a,yy,min(w,8),bh,b[col],None,0)
            c.text(a+w+12, yy+bh/2, fmt(z[key]),24,INK if key=='fps' else MUTED,2 if key=='fps' else 1)
            if key=='low' and w+180<end-a:
                c.text(end-14,yy+bh/2,'1% Low',17,MUTED,align='r')
    c.line(40,722,1880,722)
    for r,(x,w) in zip(ranked,columns(n)):
        b,z = r.b,r.result
        c.rect(x,746,w,136)
        c.text(x+20,776,label(b).upper(),21,INK,2,w-40)
        for j,(left,v,right,v2) in enumerate([
            ('FPS Médio',fmt(z['fps']),'1% Low',fmt(z['low'])),
            ('Frametime',fmt(1000/z['fps'],1,' ms'),'VRAM máx.',gb(z['local_peak_MB']))]):
            y=818+34*j
            size=18 if n==4 else 20
            offset=c.text(x+20,y,left,size,MUTED)
            c.text(x+28+offset,y,v,size,INK,1)
            offset=c.text(x+w-20,y,v2,size,INK,1,align='r')
            c.text(x+w-28-offset,y,right,size,MUTED,align='r')
    c.rect(40,906,1840,134)
    first, second = conclusion(ranked)
    offset = c.text(62,943,'Conclusão Técnica',22,INK,2)
    c.text(84+offset,943,first,21,INK,1,1760-offset)
    c.text(62,995,second,20,MUTED,0,1796)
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

