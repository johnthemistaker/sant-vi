"""Plano por padrão. --record apenas para PID já aberto. Nunca chama lançadores."""
from pathlib import Path
import argparse, ctypes as c, csv, os, shutil, subprocess as sp, time, re
from telemetry import ROOT, check, read, save
import imageio_ffmpeg
FF=imageio_ffmpeg.get_ffmpeg_exe()
PM=ROOT/'tools'/'PresentMon-2.6.1-x64.exe'

def commands(pid,seconds,epoch,monitor=0):
    pm=[str(PM),'--process_id',str(pid),'--session_name',f'Comparativo_{pid}',
        '--v1_metrics','--qpc_time','--no_track_input','--no_console_stats',
        '--timed',str(seconds+2),'--terminate_after_timed','--output_file','present.csv']
    source=f'ddagrab=output_idx={monitor}:framerate=60:draw_mouse=0:output_fmt=bgra:dup_frames=1'
    # Cada PTS recebe a hora da entrega pelo filtro, não a hora de início do processo.
    video=[FF,'-hide_banner','-n','-copyts','-filter_complex',
        f'{source},settb=AVTB,setpts=RTCTIME-{epoch}[v]','-map','[v]','-an',
        '-fps_mode','passthrough','-enc_time_base','1:1000','-c:v','hevc_nvenc',
        '-preset','p3','-tune','ll','-rc','constqp','-qp','17','-bf','0',
        '-rc-lookahead','0','-multipass','disabled','-surfaces','4','-g','120',
        '-rgb_mode','yuv420','-colorspace','bt709','-color_primaries','bt709',
        '-color_trc','bt709','-color_range','tv','-stats_enc_pre','pts.txt',
        '-stats_enc_pre_fmt','{n} {pts} {tb}','-avoid_negative_ts','disabled','capture.mkv']
    return pm,video

def counter(fn):
    x=c.c_longlong()
    check(fn(c.byref(x)),'QPC indisponível')
    return x.value

def cpu():
    a,b,d=c.c_ulonglong(),c.c_ulonglong(),c.c_ulonglong()
    check(c.windll.kernel32.GetSystemTimes(c.byref(a),c.byref(b),c.byref(d)),'GetSystemTimes')
    return a.value,b.value+d.value

class GPU:
    def __init__(self):
        self.lib=c.CDLL(str(Path(os.environ['WINDIR'])/'System32'/'nvml.dll'))
        self.h=c.c_void_p()
        check(self.lib.nvmlInit_v2()==0,'Falha NVML')
        check(self.lib.nvmlDeviceGetHandleByIndex_v2(0,c.byref(self.h))==0,'GPU 0 não encontrada')
    def sample(self):
        u=(c.c_uint*2)()
        m=(c.c_ulonglong*3)()
        check(self.lib.nvmlDeviceGetUtilizationRates(self.h,c.byref(u))==0,'Utilização NVML')
        check(self.lib.nvmlDeviceGetMemoryInfo(self.h,c.byref(m))==0,'Memória NVML')
        return u[0],round(m[2]/1048576,2)

def record(a,b,folder):
    k=c.windll.kernel32
    k.OpenProcess.restype=c.c_void_p
    proc=c.c_void_p(k.OpenProcess(0x1000,False,a.pid))
    buf=c.create_unicode_buffer(32768)
    size=c.c_ulong(len(buf))
    check(proc and k.QueryFullProcessImageNameW(proc,0,buf,c.byref(size)),'PID inválido')
    k.CloseHandle(proc)
    allowed = {b['exe'].casefold()}
    if b['id'] == 'sant':
        allowed.update(('santvi.exe', 'vodka.exe'))
    check(os.path.basename(buf.value).casefold() in allowed,'PID de outro executável')
    check(shutil.disk_usage(ROOT).free>8*2**30,'Menos de 8 GiB disponíveis')
    folder.mkdir(parents=True,exist_ok=False)
    gpu=GPU()
    freq=counter(k.QueryPerformanceFrequency)
    def clock():
        before=counter(k.QueryPerformanceCounter)
        utc=time.time_ns()//1000
        after=counter(k.QueryPerformanceCounter)
        return (before+after)//2,utc
    q0,epoch=clock()
    pm,video=commands(a.pid,a.seconds,epoch,a.monitor)
    meta=dict(pid=a.pid,build=b['id'],image=buf.value,hz=freq,q0=q0,epoch_us=epoch,
              mode=a.mode,pm=pm,video=video if a.mode=='video' else None,complete=False)
    save(folder/'clock.json',meta)
    save(folder/'sync.json',dict(start_pts_ms=None,start_qpc=None,swapchain=None,verified=False,
                               marker_error_ms=None,middle_offset_ms=None,end_offset_ms=None))
    p=v=None
    with (folder/'pm.log').open('w') as log,(folder/'ffmpeg.log').open('w') as err, \
         (folder/'sensors.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['qpc','unix_us','cpu_system_pct','gpu_pct','global_used_MiB'])
        try:
            p=sp.Popen(pm,cwd=folder,stdout=log,stderr=sp.STDOUT)
            if a.mode=='video':
                v=sp.Popen(video,cwd=folder,stdin=sp.PIPE,stdout=err,stderr=sp.STDOUT)
            start=time.monotonic()
            idle,total=cpu()
            for i in range(1,a.seconds*5+1):
                time.sleep(max(0,start+i*.2-time.monotonic()))
                check(p.poll() is None,'PresentMon encerrou, veja pm.log')
                check(v is None or v.poll() is None,'FFmpeg encerrou, veja ffmpeg.log')
                q,utc=clock()
                if i in (125,425):
                    import winsound, threading
                    meta['cue_start_qpc' if i==125 else 'cue_end_qpc']=q
                    threading.Thread(target=winsound.Beep,args=(850 if i==125 else 550,90),daemon=True).start()
                ni,nt=cpu()
                w.writerow([q,utc,round(100*(1-(ni-idle)/(nt-total)),2),*gpu.sample()])
                idle,total=ni,nt
                if i%5==0:
                    f.flush()
                    check(shutil.disk_usage(ROOT).free>5*2**30,'Reserva de disco atingida')
        finally:
            gpu.lib.nvmlShutdown()
            if v and v.poll() is None:
                try:
                    v.communicate(b'q\n',timeout=12)
                except sp.TimeoutExpired:
                    v.kill()
                    v.wait()
            if p and p.poll() is None:
                if (counter(k.QueryPerformanceCounter)-q0)/freq < a.seconds-1:
                    sp.run([str(PM),'--session_name',f'Comparativo_{a.pid}','--terminate_existing_session'],cwd=folder,stdout=log,stderr=log)
                p.wait(timeout=a.seconds+10)
    check(p.returncode==0 and (v is None or v.returncode==0),'Falha na coleta')
    check((folder/'present.csv').stat().st_size>500,'CSV vazio')
    if a.mode=='baseline' and 'cue_start_qpc' in meta:
        s=read(folder/'sync.json')
        s['start_qpc']=meta['cue_start_qpc']
        save(folder/'sync.json',s)
    meta['complete']=True
    save(folder/'clock.json',meta)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('build')
    parser.add_argument('run')
    parser.add_argument('--pid',type=int,required=True)
    parser.add_argument('--seconds',type=int,default=110)
    parser.add_argument('--monitor',type=int,default=0)
    parser.add_argument('--mode',choices=['video','baseline','external'],default='video')
    parser.add_argument('--record',action='store_true')
    a=parser.parse_args()
    check(0<a.pid and 5<=a.seconds<=600 and a.monitor>=0,'Parâmetros inválidos')
    check(all(re.fullmatch('[a-zA-Z0-9_-]+',s) for s in (a.build,a.run)),'ID inválido')
    b=next(b for b in read(ROOT/'builds.json')['builds'] if b['id']==a.build)
    folder=ROOT/'runs'/a.build/a.run
    if a.record:
        record(a,b,folder)
    else:
        print('PLANO',folder)
        for cmd in commands(a.pid,a.seconds,'EPOCH_US',a.monitor)[:2 if a.mode=='video' else 1]:
            print(sp.list2cmdline(cmd))


