"""Teste de layout com a mesma ilustração fornecida para todas as builds.
A telemetria é sintética. Nenhuma coleta de desktop, GPU ou jogo é iniciada.
"""
import csv
import datetime as dt
import math
import random
import shutil
import subprocess as sp
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageChops, ImageStat
from analysis_run import Run
from compose import (FF, ZOOM_Y, Canvas, EDGE, END, GAP, batches, conclusion, gameplay, layout, render, roi,
                     columns, summary, source_frame, zoom_page, zoom_time)
from sync import inspect, fit
from telemetry import ROOT, read, save, stats, latest

TESTS=ROOT/'tests'
EPOCH=1735689600000000


def source(folder):
    ref=ROOT/'referencias'/'ref-usuario-parte-1-comparativo.png'
    # Quadro da primeira coluna, sem rótulos. Mesma fonte para todas as tomadas.
    sp.run([FF,'-v','error','-copyts','-threads','1','-i',str(ref),'-filter_threads','1',
        '-vf','crop=584:329:55:171,scale=1920:1080:flags=lanczos:out_color_matrix=bt709,'
              'format=yuv420p,loop=loop=479:size=1:start=0,settb=AVTB,setpts=N*1000000/60+320000',
        '-an','-fps_mode','passthrough','-enc_time_base','1:1000','-c:v','libx264',
        '-threads','1','-preset','ultrafast','-crf','15','-bf','0','-colorspace','bt709',
        '-stats_enc_pre','pts.txt','-stats_enc_pre_fmt','{n} {pts} {tb}',
        '-avoid_negative_ts','disabled','capture.mkv'],cwd=folder,check=True)
    (folder/'pm.log').write_text('')
    save(folder/'sync.json',dict(start_pts_ms=720,verified=False,middle_offset_ms=0,end_offset_ms=0))
    inspect(folder,640,150)
    assert any(folder.glob('frames-640/*_720.0000ms.jpg'))
    marks=[340,410,470,530,6900,7000,7100,7200]
    for name,values in [('pre',marks[:4]),('post',marks[4:])]:
        save(folder/(name+'.json'),[x*10000 for x in values])
    save(folder/'clock.json',dict(q0=0,hz=10000000,mode='video'))
    fit(folder,marks)
    sync=read(folder/'sync.json')
    assert sync['start_qpc']==7200000 and sync['marker_error_ms']<.001
    sync['verified']=True
    save(folder/'sync.json',sync)


def fixture(folder,b,i):
    rng=random.Random(711+i)
    base=[43.8,53.4,46.5,49.8][i]
    mem=[6782,5816,6333,6156][i]
    prep=[12.2,8.3,6.1,7.3][i]
    save(folder/'clock.json',dict(build=b['id'],pid=123,image=b['exe'],hz=10000000,
                                  epoch_us=EPOCH,mode='video',complete=True))
    log=[]
    for tick in (0.3,5.3):
        stamp=dt.datetime.fromtimestamp(EPOCH/1e6+tick,dt.timezone.utc).isoformat()
        log.append(f"{stamp} INFO host: card's own in use {mem+int(tick*9)} MB of a budget of 7020 MB, the PC's shared with the card in use 700 MB of 15444 MB")
        log.append(f'{stamp} INFO host: {1000/base:.1f} fps, {base} ms/frame ({prep} ms preparing: copies 0.1 ms), 200 draws/frame; (0 being made)')
    if b.get('pressure'):
        log.append('2025-01-01T00:00:01.250000Z INFO host: streaming pressure: level=2')
        log.append('2025-01-01T00:00:03.250000Z INFO host: streaming pressure: level=4')
    (folder/'play.err').write_text('\n'.join(log))
    with (folder/'sensors.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['qpc','unix_us','cpu','gpu','vram'])
        for j in range(41):
            w.writerow([j*2000000,EPOCH+j*200000,40+i+rng.randrange(-3,4),rng.randrange(96,101),mem+320])
    with (folder/'present.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['ProcessID','SwapChainAddress','QPCTime','msBetweenPresents','Dropped'])
        q=0
        j=0
        while q<77000000:
            ms=base+2.2*math.sin(j/6)+rng.uniform(-3,3)
            if j in (37+i*2,79-i,110+i):
                ms+=rng.randrange(12,29)
            ticks=round(ms*10000)
            q+=ticks
            w.writerow([123,'0x1',q,ticks/10000,int(j==51)])
            j+=1
    r=Run(b,6,folder,True)
    r.prepare()
    assert r.result['dropped']==1 and r.result['n']>100
    assert abs(r.cumulative[-1]['low']-r.result['low'])<.00001
    assert latest(r.prep,5,7)==(prep,) and latest(r.prep,13,7) is None
    if b.get('pressure'):
        assert r.values(.1)[-1] is None and r.values(1)[-1]==(2,) and r.values(5)[-1]==(4,)
        assert r.result['pressure_peak']==4
    else:
        assert r.result['pressure_peak'] is None
    return r


def check_video(out,cfg):
    fps=cfg['fps']
    count=fps*(cfg['duration']+cfg['zoom']['seconds']+cfg['summary_seconds'])
    result=sp.run([FF,'-hide_banner','-xerror','-threads','1','-i',str(out),
                   '-progress','pipe:1','-f','null','-'],capture_output=True,text=True,check=True)
    assert f"{cfg['width']}x{cfg['width']*9//16}" in result.stderr
    assert f'frame={count}' in result.stdout.splitlines()
    if cfg['width']==1920:
        # Compare os dois lados de cada corte com os PNGs gerados antes do encoder.
        n=int(out.stem[-1])
        a=cfg['duration']*fps
        b=a+cfg['zoom']['seconds']*fps
        vf=f"select=eq(n\\,{a-1})+eq(n\\,{a})+eq(n\\,{b-1})+eq(n\\,{b}),scale=480:270"
        raw=sp.check_output([FF,'-v','error','-threads','1','-i',str(out),
             '-filter_threads','1','-vf',vf,'-fps_mode','passthrough','-pix_fmt','rgb24',
             '-threads','1','-f','rawvideo','-'])
        stride=480*270*3
        assert len(raw)==4*stride
        for k,kind in enumerate(['live','zoom','zoom','numbers']):
            frame=Image.frombytes('RGB',(480,270),raw[k*stride:(k+1)*stride])
            with Image.open(TESTS/f'{kind}-{n}.png') as img:
                delta=ImageChops.difference(frame,img.resize(frame.size))
            assert max(ImageStat.Stat(delta).mean)<5, (n,k,kind,ImageStat.Stat(delta).mean)
        print('OK cortes exatos de gameplay para zoom e resumo')
    print('OK',out.name,cfg['width'],'px',fps,'fps',count,'quadros decodificados')


def audit_layout(runs,cfg,ref):
    from unittest.mock import patch
    # Audita os limites das letras em pixels de saída, inclusive quando falta telemetria.
    draw=Canvas.text
    def inspect_text(self,x,y,s,size=20,color=None,weight=0,width=1840,align='l'):
        from compose import font, INK
        length=draw(self,x,y,s,size,color or INK,weight,width,align)
        while size>14 and self.measure(s,size,weight)>width:
            size-=1
        box=self.d.textbbox(self.xy(x,y),s,font=font(size*self.s,weight),anchor=align+'m')
        a,b,c,d=box
        assert 0<=a<=c<=self.im.width and 0<=b<=d<=self.im.height,(s,box)
        if not hasattr(self,'bounds'):
            self.bounds=[]
        for (l,t,r,u),text in self.bounds:
            assert a>=r or b>=u or c<=l or d<=t,(s,text,box,(l,t,r,u))
        self.bounds.append((box,s))
        return length
    with patch.object(Canvas,'text',inspect_text):
        for width in (1920,3840):
            config=dict(cfg,width=width)
            for n in (3,4):
                col=columns(n)
                assert col[0][0]==EDGE and sum(col[-1])==END
                assert all(b[0]-sum(a)==GAP for a,b in zip(col,col[1:]))
                group=runs[:n]
                for time in (0,.5,1.9,5.75):
                    gameplay(group,config,time,True)
                summary(group,config,True)
                zoom_page(group,config,[ref]*n,True)
    print('OK margens, caixas de texto e leituras ausentes em 1080p e 4K')


def test():
    cfg=read(ROOT/'builds.json')
    cfg.update(duration=6,fps=12,width=1920,summary_seconds=3)
    cfg['zoom'].update(at_s=5.75,seconds=2,center=[1196,326])
    builds=cfg['builds']+[read(ROOT/'design'/'vodka.json')]
    assert [len(x) for x in batches(builds+[builds[0]])]==[3,2]
    assert stats([(0,25,0)]*100+[(1,170,0),(2,120,0)])['stutters']==1
    with tempfile.TemporaryDirectory(dir=TESTS) as tmp:
        folder=Path(tmp)
        source(folder)
        runs=[fixture(folder,b,i) for i,b in enumerate(builds)]
        ref=source_frame(runs[0],cfg['fps'],zoom_time(cfg))
        audit_layout(runs,cfg,ref)
        assert 'Empate' in conclusion([runs[0],runs[0]])[0]
        for n in (1,2,3,4):
            group=runs[:n]
            gameplay(group,cfg,0,True)
            summary(group,cfg,True)
            zoom=zoom_page(group,cfg,[ref]*n,True)
            x,y,x2,y2=roi(cfg,n)
            orig=ref.crop((x,y,x2,y2))
            for left,width in columns(n):
                a=round(left+width/2)-orig.width
                region=zoom.crop((a,ZOOM_Y,a+orig.width*2,ZOOM_Y+orig.height*2))
                assert ImageChops.difference(region,orig.resize(region.size,Image.Resampling.NEAREST)).getbbox() is None
            if n<3:
                continue
            out=folder/f'demo{n}.mp4'
            render(group,cfg,out,True,TESTS)
            check_video(out,cfg)
            shutil.copyfile(out,TESTS/out.name)
            print('OK',n,'builds, zoom 2× pixel a pixel, pressão, CPU Prep e resumo')
        if '4k' in sys.argv:
            uhd=dict(cfg,width=3840,fps=60,duration=1,summary_seconds=1,zoom=dict(cfg['zoom'],seconds=1,at_s=.5))
            for n in (3,4):
                out=folder/f'master{n}.mp4'
                render(runs[:n],uhd,out,True)
                check_video(out,uhd)
        s=read(folder/'sync.json')
        s['marker_error_ms']=18
        save(folder/'sync.json',s)
        try:
            Run(builds[-1],6,folder,True)
        except ValueError as e:
            assert 'sincronismo' in str(e)
        else:
            raise AssertionError('Não bloqueou sincronismo incorreto')
        print('OK bloqueio do sincronismo inválido')


if __name__=='__main__':
    test()

