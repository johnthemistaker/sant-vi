"""Read-only NVML sampler, kept outside the game and the session supervisor."""
import ctypes as c, csv, datetime, json, math, os, sys, time, threading, traceback
from pathlib import Path
from statistics import median
import re,bisect

u=c.c_uint
ll=c.c_ulonglong
ptr=c.c_void_p
n=c.CDLL('C:/Windows/System32/nvml.dll')
K=c.WinDLL('kernel32')
K.OpenProcess.restype=ptr
GPU=ptr()
STEP=.25
GPM={1:'graphics_active_pct',2:'sm_busy_pct',3:'sm_occupancy_pct',5:'tensor_pct',
     10:'dram_bw_pct',12:'fp32_pct',20:'pcie_tx_mib_s',21:'pcie_rx_mib_s'}
class Metric(c.Structure):
    _fields_=[('id',u),('ret',u),('value',c.c_double),('names',ptr*3)]
class Get(c.Structure):
    _fields_=[('version',u),('count',u),('a',ptr),('b',ptr),('metrics',Metric*512)]
class Field(c.Structure):
    _fields_=[('id',u),('scope',u),('stamp',c.c_longlong),('latency',c.c_longlong),
              ('type',u),('ret',u),('value',ll)]
def required(rc,what):
    if rc:raise RuntimeError(f'{what}: NVML {rc}')
def number(name,*args,T=u):
    v=T()
    if getattr(n,'nvmlDeviceGet'+name)(GPU,*args,c.byref(v)):return None
    return v.value
def init():
    required(n.nvmlInit_v2(),'init')
    count=u()
    required(n.nvmlDeviceGetCount_v2(c.byref(count)),'count')
    if count.value!=1:raise RuntimeError('Esperada uma unica GPU NVIDIA')
    required(n.nvmlDeviceGetHandleByIndex_v2(0,c.byref(GPU)),'device')
    name=c.create_string_buffer(128)
    required(n.nvmlDeviceGetName(GPU,name,len(name)),'name')
    drv=c.create_string_buffer(128)
    required(n.nvmlSystemGetDriverVersion(drv,len(drv)),'driver')
    support=(u*2)(1)
    required(n.nvmlGpmQueryDeviceSupport(GPU,support),'GPM')
    if support[1]!=1:raise RuntimeError('GPM indisponivel')
    return dict(device=name.value.decode(),driver=drv.value.decode(),period_ms=250,
        default_mw=number('PowerManagementDefaultLimit'),scope='GPU inteira; CPU do processo em equivalentes de nucleos',
        clock='unix_us UTC. GPM desde gpm_start_us. Potencia media em 1 s. Cruzar com end_unix_us de play.err.')
def read(a,b,begin):
    start=time.time_ns()//1000
    out={'unix_us':start,'gpm_start_us':begin,'gpm_interval_ms':round((start-begin)/1000,2)}
    rc=n.nvmlGpmSampleGet(GPU,b)
    q=Get(1,len(GPM),a,b)
    for i,key in enumerate(GPM):q.metrics[i].id=key
    rc=rc or n.nvmlGpmMetricsGet(c.byref(q))
    errors=[]
    for i,col in enumerate(GPM.values()):
        m=q.metrics[i]
        ok=not (rc or m.ret) and math.isfinite(m.value) and 0<=m.value<1e8
        out[col]=round(m.value,3) if ok else None
        if not ok:errors.append(f'{col}={rc or m.ret}')
    out['gpm_errors']='|'.join(errors)
    power=(Field*2)(Field(185),Field(186))
    ret=n.nvmlDeviceGetFieldValues(GPU,2,power)
    for key,v in zip(('avg','instant'),power):
        ok=not(ret or v.ret) and v.type==1
        out['power_'+key+'_w']=v.value/1000 if ok else None
        out['power_'+key+'_us']=v.stamp if ok else None
    util=(u*2)()
    ok=n.nvmlDeviceGetUtilizationRates(GPU,util)==0
    out['gpu_pct']=util[0] if ok else None
    out['mem_io_active_pct']=util[1] if ok else None
    mem=(ll*3)()
    out['vram_device_mib']=round( mem[2]/2**20,1) if not n.nvmlDeviceGetMemoryInfo(GPU,mem) else None
    for i,k in enumerate(('graphics_mhz','sm_mhz','mem_mhz')):out[k]=number('ClockInfo',i)
    out['temperature_c']=number('Temperature',0)
    out['pstate']=number('PerformanceState')
    out['limit_mw']=number('EnforcedPowerLimit')
    out['clock_events_mask']=number('CurrentClocksEventReasons',T=ll)
    out['energy_mj']=number('TotalEnergyConsumption',T=ll)
    out['read_us']=time.time_ns()//1000-start
    return out

def samplelogs(logs):
    stop=threading.Event()
    proc=[0]
    def parent():
        try:
            for line in sys.stdin:
                if line.strip()=='stop':break
                proc[0]=int(line)
        finally:stop.set()
    threading.Thread(target=parent,daemon=True).start()
    meta=init()
    slots=[ptr(),ptr()]
    h=None
    count=bad=0
    prev=None
    try:
        for x in slots:required(n.nvmlGpmSampleAlloc(c.byref(x)),'GPM alloc')
        a,b=slots
        required(n.nvmlGpmSampleGet(GPU,a),'GPM sample')
        begin=time.time_ns()//1000
        deadline=time.monotonic()+STEP
        with (logs/'gpu.csv').open('x',encoding='utf8',newline='') as f:
            while not stop.wait(max(.001,deadline-time.monotonic())):
                row=read(a,b,begin)
                begin=row['unix_us']
                a,b=b,a
                row.update(pid=proc[0],cpu_cores=None,foreground=None)
                if proc[0] and not h:
                    h=ptr(K.OpenProcess(0x1000,False,proc[0]))
                if h:
                    times=(ll*4)()
                    if K.GetProcessTimes(h,*[c.byref(times,i*8) for i in range(4)]):
                        ticks=times[2]+times[3]
                        now=time.perf_counter()
                        if prev:row['cpu_cores']=round((ticks-prev[0])/1e7/(now-prev[1]),3)
                        prev=(ticks,now)
                    user=c.windll.user32
                    user.GetForegroundWindow.restype=ptr
                    fg=u()
                    user.GetWindowThreadProcessId(ptr(user.GetForegroundWindow()),c.byref(fg))
                    row['foreground']=int(fg.value==proc[0])
                if not count:
                    for key in ('power_avg_w','power_instant_w','sm_busy_pct','sm_occupancy_pct','dram_bw_pct','gpu_pct','graphics_mhz'):
                        if row[key] is None:raise RuntimeError('Sem leitura de '+key)
                    writer=csv.DictWriter(f,fieldnames=list(row))
                    writer.writeheader()
                    meta.update(start_us=begin,columns=list(row))
                    (logs/'gpu.json').write_text(json.dumps(meta,indent=2),encoding='utf8')
                writer.writerow(row)
                f.flush()
                count+=1
                bad+=bool(row['gpm_errors'] or row['power_instant_w'] is None)
                if count==1:print('ready',flush=True)
                deadline+=STEP
                if deadline<time.monotonic():deadline=time.monotonic()+STEP
    finally:
        if h:K.CloseHandle(h)
        for x in slots:
            if x:n.nvmlGpmSampleFree(x)
        n.nvmlShutdown()
        (logs/'gpu-fim.json').write_text(json.dumps(dict(samples=count,partial=bad,end_us=time.time_ns()//1000)),encoding='utf8')

def summarize(logs):
    if not (logs/'play.err').exists():return
    with (logs/'gpu.csv').open(encoding='utf8') as f:
        rows=[r for r in csv.DictReader(f) if int(r['pid'])]
    stamps=[int(r['unix_us']) for r in rows]
    blocks=[]
    with (logs/'play.err').open(encoding='utf8',errors='replace') as err:
        for line in err:
            line=re.sub(r'\x1b\[[\d;]*m','',line)
            m=re.search(r'::host: ([\d.]+) fps, .*? (\d+) draws/frame',line)
            if m and blocks:
                blocks[-1].update(draws_per_frame=int(m[2]),host_fps=float(m[1]))
            m=re.search(r'title present intervals raw end_unix_us=(\d+) samples_us=\[([\d, ]+)\]',line)
            if m:
                iv=[int(x) for x in m[2].split(',')]
                end=int(m[1])
                total=sum(iv)
                if total<=0:continue
                start=end-total
                samples=rows[bisect.bisect_right(stamps,start):bisect.bisect_right(stamps,end)]
                block=dict(start_us=start,end_us=end,frames=len(iv),fps=round(1e6*len(iv)/total,2),
                    p95_ms=sorted(iv)[math.ceil(len(iv)*.95)-1]/1000,max_ms=max(iv)/1000,
                    stalls_gt100=sum(x>100000 for x in iv),samples=len(samples))
                for k in ['foreground','gpu_pct','power_avg_w','power_instant_w','cpu_cores','graphics_mhz','mem_mhz','vram_device_mib',*GPM.values()]:
                    vals=[float(x[k]) for x in samples if x.get(k)]
                    block['median_'+k]=round(median(vals),3) if vals else None
                blocks.append(block)
            if 'cardzones:' in line and 'time by what ran' in line and blocks:
                for name,tag in [('graphics_ms','graphics queue'),('gap_ms','between lists'),
                    ('not_sent_ms','a submission not yet sent'),('behind_copy_wait_ms','behind a wait for the copy queue')]:
                    m=re.search(tag+r' ([\d.]+)',line)
                    blocks[-1][name]=float(m[1]) if m else None
    if blocks:
        with (logs/'gpu-blocos.csv').open('x',encoding='utf8',newline='') as out:
            w=csv.DictWriter(out,fieldnames=list(dict.fromkeys(k for b in blocks for k in b)))
            w.writeheader()
            w.writerows(blocks)
if __name__=='__main__':
    path=Path(sys.argv[1])
    if sys.argv[2]=='sample':samplelogs(path)
    elif sys.argv[2]=='summary':summarize(path)
