"""Cartela de sincronismo fora do trecho. Nunca se sobrepõe ao jogo."""
import argparse, ctypes as c, time, subprocess as sp, re, statistics
from pathlib import Path
from capture import FF, counter
from telemetry import ROOT, save, read, check

def slate(path, pos):
    import tkinter as tk
    target=path/(pos+'.json')
    check(not target.exists(),'Cartela já registrada')
    ui=tk.Tk()
    ui.title('Sincronismo • '+pos)
    w,h=ui.winfo_screenwidth(),ui.winfo_screenheight()
    ui.geometry(f'640x400+{(w-640)//2}+{(h-400)//2}')
    ui.configure(bg='black')
    ui.update()
    time.sleep(.65)
    points=[]
    for color in ('white','black','white','black'):
        ui.configure(bg=color)
        ui.update()
        check(c.windll.dwmapi.DwmFlush()==0,'Falha no DWM')
        points.append(counter(c.windll.kernel32.QueryPerformanceCounter))
        time.sleep(.4)
    ui.destroy()
    save(target,points)

def fit(path,marks):
    m=read(path/'clock.json')
    check(m['mode'] in ('video','external'),'Esta tomada não tem vídeo')
    s=read(path/'sync.json')
    hz=m['hz']
    # PTS absolutos, em ms, dos quatro inícios de cor em cada cartela.
    q=[q/hz for name in ('pre','post') for q in read(path/(name+'.json'))]
    check(len(marks)==len(q)==8 and all(a<b for a,b in zip(marks,marks[1:])),'Informe oito PTS crescentes')
    offsets=[p-u*1000 for p,u in zip(marks,q)]
    med=statistics.median(offsets)
    error=max(abs(x-med) for x in offsets)
    s.update(verified=False,marker_error_ms=error,slate_pts_ms=marks)
    check(s.get('start_pts_ms') is not None and marks[3]<s['start_pts_ms']<marks[4],'Defina a âncora entre as cartelas')
    s['start_qpc']=round((s['start_pts_ms']-med)*hz/1000)
    s['latency_ms']=med+1000*m['q0']/hz
    save(path/'sync.json',s)
    print('Erro máximo em ms',round(error,3),'deslocamento em ms',round(s['latency_ms'],3))
    check(error<=1000/60,'Cartelas inconsistentes, repita a tomada')

def inspect(path,start,duration):
    # ffmpeg -copyts mantém tempo absoluto, showinfo imprime os PTS de cada imagem.
    target=path/f'frames-{start}'
    target.mkdir(exist_ok=False)
    cmd=[FF,'-hide_banner','-nostdin','-copyts','-threads','2','-i',str(path/'capture.mkv'),
         '-vf',f"trim=start={start/1000}:end={(start+duration)/1000},showinfo,scale=960:540",
         '-an','-fps_mode','passthrough','-q:v','2','-threads','2',str(target/'%05d.jpg')]
    r=sp.run(cmd,stdout=sp.DEVNULL,stderr=sp.PIPE,text=True,errors='replace',check=True)
    tb=re.search(r'config in time_base:\s*(\d+)/(\d+)',r.stderr)
    check(tb,'Tempo de vídeo indisponível')
    pts=[round(int(v)*1000*int(tb[1])/int(tb[2]),4) for v in re.findall(r'\bn:\s*\d+\s+pts:\s*(-?\d+)',r.stderr)]
    check(len(pts)==len(list(target.glob('*.jpg')))>0,'Contagem de quadros inválida')
    for i,p in enumerate(pts,1):
        (target/f'{i:05d}.jpg').rename(target/f'{i:05d}_{p:.4f}ms.jpg')
    print(target,len(pts),'quadros')

if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('take')
    a.add_argument('action',choices=['pre','post','frames','fit'])
    a.add_argument('values',type=float,nargs='*')
    p=a.parse_args()
    check(re.fullmatch('[a-zA-Z0-9_-]+/[a-zA-Z0-9_-]+',p.take),'Identificador inválido')
    folder=ROOT/'runs'/p.take
    if p.action=='frames':
        check(len(p.values)==2 and 0<p.values[1]<=10000,'Início e duração em ms, máximo 10 s')
        inspect(folder,*map(int,p.values))
    elif p.action=='fit':
        fit(folder,p.values)
    else:
        slate(folder,p.action)

