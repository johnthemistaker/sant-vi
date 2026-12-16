"""Auditoria da tomada, alinhamento e métricas. Tempos relativos em segundos."""
import csv, statistics, math, re
from bisect import bisect_right
from fractions import Fraction
from telemetry import check, read, save, latest, native, presents, stats, ROOT

class Run:
    def __init__(self,b,duration,path,final=False):
        self.b,self.path,self.duration=b,path,duration
        m=read(path/'clock.json')
        s=read(path/'sync.json')
        check(m['build']==b['id'] and m['complete'],'Coleta incompleta ou build incorreta')
        check(m['image'].split('\\')[-1].lower()==b['exe'].lower(),'Imagem do PID incorreta')
        check(not re.search(r'(?i)(?:[1-9]\d* (?:events|buffers) lost|lost [1-9]\d* (?:events|buffers)|error:)',(path/'pm.log').read_text(errors='replace')),'Verifique perdas ETW')
        hz=m['hz']
        self.video=path/'capture.mkv'
        self.pts=s.get('start_pts_ms')
        with (path/'sensors.csv').open() as f:
            rows=[list(map(float,r)) for r in list(csv.reader(f))[1:]]
        check(len(rows)>2,'Sensores ausentes')
        pairs=[(q/hz,u/1e6) for q,u,*_ in rows]
        delta=statistics.median(u-q for q,u in pairs)
        check(max(abs(u-q-delta) for q,u in pairs)<.005,'Desvio UTC/QPC maior que 5 ms')
        check(all(0<y[0]-x[0]<.6 for x,y in zip(pairs,pairs[1:])),'Lacuna nos sensores')
        if m['mode']=='video':
            check(self.pts is not None,'Defina start_pts_ms (PTS absoluto do MKV)')
            pts=[]
            for line in (path/'pts.txt').read_text().splitlines():
                n,p,tb=line.split()
                check(int(n)==len(pts),'Quadro ausente no índice')
                pts.append(float(int(p)*Fraction(tb))*1000)
            check(pts[0]<=self.pts and pts[-1]>=self.pts+duration*1000,'Cobertura insuficiente de vídeo')
            check(min(abs(x-self.pts) for x in pts)<1,'Âncora não coincide com um PTS')
            check(all(y>x for x,y in zip(pts,pts[1:])),'PTS sem monotonicidade')
            self.max_gap=max(y-x for x,y in zip(pts,pts[1:]) if self.pts<=x<self.pts+duration*1000)
            check(self.max_gap<50,'Lacuna de captura de 50 ms ou mais')
            qstart=m['epoch_us']/1e6+self.pts/1000-delta-s.get('latency_ms',0)/1000
        else:
            check(s.get('start_qpc') is not None,'Informe start_qpc independente')
            qstart=s['start_qpc']/hz
            self.max_gap=None
        if final:
            check(self.pts is not None and self.video.is_file() and m['mode']!='baseline','Falta vídeo')
            check(len(s.get('slate_pts_ms',[]))==8 and s['slate_pts_ms'][3]<self.pts and self.pts+duration*1000<s['slate_pts_ms'][4],'Cartelas ausentes ou dentro da rota')
            check(s['verified'] is True,'Auditoria manual pendente')
            check(abs(s['marker_error_ms'])<=1000/60,'Erro de sincronismo superior a um quadro')
            check(max(abs(s[k]) for k in ['middle_offset_ms','end_offset_ms'])<=250,'Rota divergente')
        self.t0=qstart
        self.utc=qstart+delta
        check(pairs[0][0]<=qstart and pairs[-1][0]>=qstart+duration,'Sensores fora da rota')
        self.sensors=[(q/hz-qstart,c,g,v) for q,u,c,g,v in rows]
        frames=presents(path/'present.csv',m['pid'],hz,s.get('swapchain'))
        check(frames and frames[0][0]<qstart and frames[-1][0]>=qstart+duration,'ETW sem pré ou pós-rolagem')
        self.frames=[(q-qstart,d,lost) for q,d,lost in frames if qstart<=q<qstart+duration]
        check(len(self.frames)>=10,'Poucos presents')
        self.result=stats(self.frames)
        self.result['capture_gap_max_ms']=self.max_gap
        data=native(path/'play.err')
        self.prep=[(u-self.utc,ms) for u,ms in data['prep']]
        self.mem=[(u-self.utc,*x) for u,*x in data['memory']]
        self.level=[(u-self.utc,n) for u,n in data['pressure']]
        self.windows=[r for r in data['windows'] if self.utc<=r[0]<self.utc+duration]
        if final:
            check(self.windows and all(r[3]>1 and r[4]==0 for r in self.windows),'Menu ou pipelines em criação')
            check(all(latest(self.mem,t,12) for t in range(duration+1)),'Memória nativa ausente ou antiga')
        measured=[r for r in self.mem if 0<=r[0]<duration]
        samples=[r for r in self.sensors if 0<=r[0]<duration]
        self.result.update(cpu=statistics.mean(x[1] for x in samples),gpu=statistics.mean(x[2] for x in samples),
            global_peak_MiB=max(x[3] for x in samples),local_peak_MB=max((x[1] for x in measured),default=None),
            shared_peak_MB=max((x[3] for x in measured),default=None),headroom_MB=min((x[2]-x[1] for x in measured),default=None),
            pressure_peak=max([x[1] for x in self.level if 0<=x[0]<duration]+list(latest(self.level,0,math.inf) or []),default=None))
        self.result['raw_intervals_in_log']=sum(len(r[1]) for r in data['raw'])
        self.result['utc_start']=self.utc

    def values(self,t):
        i=bisect_right(self.frames,t,key=lambda r:r[0])
        j=bisect_right(self.frames,t-1,key=lambda r:r[0])
        l=bisect_right(self.frames,t-5,key=lambda r:r[0])
        now=self.frames[j:i]
        fps=1000*len(now)/sum(r[1] for r in now) if now else None
        return (fps,self.cumulative[i],self.frames[l:i],latest(self.sensors,t,.6),
                latest(self.mem,t,12),latest(self.level,t,math.inf))

    def prepare(self):
        from bisect import insort
        self.cumulative=[{}]
        ordered=[]
        events=0
        previous=False
        for i,(_,d,_) in enumerate(self.frames):
            insort(ordered,-d)
            peak=d>(max(50,2*statistics.median(r[1] for r in self.frames[i-30 if i>=30 else 0:i])) if i>=10 else 100)
            events+=int(peak and not previous)
            previous=peak
            k=math.ceil((i+1)*.01)
            self.cumulative.append(dict(low=-1000*k/sum(ordered[:k]) if i>=99 else None,stutters=events))

if __name__=='__main__':
    import sys
    cfg=read(ROOT/'builds.json')
    for x in sys.argv[1:]:
        bid,rid=x.split('/')
        b=next(b for b in cfg['builds'] if b['id']==bid)
        r=Run(b,cfg['duration'],ROOT/'runs'/bid/rid)
        save(ROOT/'reports'/f'{bid}-{rid}.json',r.result)
        print(bid,rid,r.result)



