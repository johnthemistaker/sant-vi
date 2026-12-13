"""Collect once per attempt. Emit one status for the orchestrator, including failures."""
import datetime as dt
import json
import re
import statistics
from score import read, route

def check(ok, message):
    if not ok:
        raise ValueError(message)

def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))

def start(root):
    root.mkdir(exist_ok=True)
    check(root.resolve()==root, "pasta de resultados")
    with (root/"rodada.jsonl").open("x",encoding="utf8") as f:
        print(json.dumps({"start":dt.datetime.now().astimezone().isoformat()}),file=f)

def record(root,seq,arm,name,why,result):
    with (root/"rodada.jsonl").open("a",encoding="utf8") as f:
        print(json.dumps(dict(seq=seq,arm=arm,name=name,reason=why,result=result),allow_nan=False),file=f)

PHASES = ("enter","plan","dependencies","sweep","slots","order","collect","watch_recheck",
          "steps_flush","snapshots","uploads","before","async_issue_us","sync_before_issue_us")

def phases(lines,frames):
    totals=dict.fromkeys(PHASES,0)
    count=0
    for line in lines:
        if "S31 submit us" not in line:
            continue
        fields={k:int(v) for k,v in re.findall(r"\b([a-z_]+)=(\d+)",line)}
        check(fields["total"]==sum(fields[k] for k in PHASES),"tempo de submissão inconsistente")
        for k in PHASES:
            totals[k]+=fields[k]
        count+=1
    return dict(submissions=count,ms={k:v/1000/frames for k,v in totals.items()})

def lane(lines,lo,hi):
    # 08e3148 reports counters for a five-second block divided by the very
    # last one-second bucket. Undo the division and use the raw interval count.
    # A fixed build with matching denominators has a scale of exactly one.
    blocks=[]
    count=None
    pending=None
    for line in lines:
        if "times between presents over" in line:
            count=int(re.search(r'times between presents over (\d+) frames',line)[1])
            pending=None
        elif "flow per frame:" in line:
            pending=line
        elif "submit ahead (LARP_SUBMIT_AHEAD), a frame over" in line and count:
            t=dt.datetime.fromisoformat(line.split()[0]).timestamp()
            if not lo<=t<hi:
                continue
            reported=int(re.search(r'a frame over (\d+) frames',line)[1])
            factor=reported/count
            block=dict(count=count,reported=reported)
            for k,pattern in [('present',r'([\d.]+) ms waiting at present'),('fence',r'([\d.]+) at a fence'),
                            ('full',r'([\d.]+) for room in a full line'),('calls',r'([\d.]+) title submissions'),
                            ('service',r'([\d.]+) ms running them'),('drains',r'waiting at present \(([\d.]+)\)')]:
                block[k]=float(re.search(pattern,line)[1])*factor
            if pending:
                for k,f in [('join','join_ms'),('batches','batches'),('pending','pending_at_title'),('at_worker','pending_at_worker')]:
                    block[k]=float(re.search(f+r'=([\d.]+)',pending)[1])*factor
            blocks.append(block)
            count=None
            pending=None
    if not blocks:
        return {}
    return {key:statistics.median(b[key] for b in blocks) for key in blocks[0] if key not in ('count','reported')}

def inspect_run(log, arm, digest, flags):
    cfg=load(log/"config.json")
    check(cfg["arm"]==arm and cfg["sha256"]==digest and cfg["auto"],"binário ou braço")
    check(all(cfg["env"].get(k)==v for k,v in flags.items()),"perfil")
    result=load(log/"route-result.json")
    points=result["points"]
    check(result["ok"] and [(p[0],p[2]) for p in points]==[("caixa",50),("palmeiras",59),("NW3",69)],"marcos")
    m=load(log/"medicao.json")
    check(m["first"]==points[0][1] and m["last"]==points[-1][1],"limites")
    check(m["draws"] and m["draws"]>0,"sem desenhos na rota")
    check(m["drops"]==0 and not m["errors"] and not m["discontinuities"],"integridade")
    settings=next(l for l in read(log/"play.log") if "fixed by the environment:" in l)
    check(all(k in settings for k in ("texture_detail=full","lighting_quality=high","reflection_quality=medium",
              "upscaler_mode=quality","resolution=1920x1080 (LARP_RESOLUTION)","frame_generation=off (LARP_FRAME_GENERATION)",
              "upscaler_mode=0.6666666666666666 (LARP_UPSCALER_SCALE)","reflex=boost")),"configuração efetiva")
    lines=read(log/"play.err")
    check(not any(re.search(r"(?:order_violations|sent_with_unsent_dependency)=[1-9]",l) for l in lines),"ordem de envio")
    made=[x for x in lines if "DLSS: feature made" in x]
    check(made and all('render=1280x720 output=1920x1080 perf_quality=2 preset="K"' in x
                       and 'ray_reconstruction=false' in x for x in made),"DLSS")
    check(any('threads=6 priority=' in x for x in lines),"tradutores")
    check(any('submit ahead (LARP_SUBMIT_AHEAD=1): title queue calls' in x for x in lines)==(arm in "DF"),"envio")
    check(any('flow: closed recordings join' in x for x in lines)==(arm=="F"),"fluxo")
    events=read(log/"events.log")
    def at(n):
        return next(dt.datetime.fromisoformat(l.split()[0]).timestamp() for l in events if l.endswith("capture %04d"%n))
    lo,hi=at(m["first"]),at(m["last"])
    measured=[]
    for line in lines:
        try:
            t=dt.datetime.fromisoformat(line.split()[0]).timestamp()
        except (ValueError,IndexError,OverflowError):
            continue
        if lo<=t<hi:
            measured.append(line)
    def med(pattern):
        v=[float(match[1]) for l in measured if (match:=re.search(pattern,l))]
        return statistics.median(v) if v else None
    data=route(log,extended=True)
    data.update(prep=m["prep"],execute=med(r'ExecuteCommandLists ([\d.]+)'),boot_menu=m["boot_menu_s"],
                seed=cfg["seed"],correction=result["correction"],pso=m["wait"],
                join=None,batches=None,pending=None,at_worker=None,present=None,fence=None,full=None,
                present_title=med(r'the present ([\d.]+) \('),vram_peak=m["local_peak"],
                excluded_dram=m.get("excluded_dram_samples",0),sensor_samples=m.get("sensor_samples"))
    data.update(lane(lines,lo,hi))
    if arm in ('D','F'):
        check(data['present'] is not None,'sem blocos completos de envio')
    check(all(data[k] is not None for k in ("gpu","notSent","execute","draws","prep")),"telemetria")
    if arm=="W":
        data["phases"]=phases(measured,data["route"]["frames"])
    if arm=="F":
        check((data["batches"] or 0)>0,"nenhum lote transferido")
    return data

def summarize(root,order):
    entries=[json.loads(l) for l in (root/"rodada.jsonl").read_text(encoding="utf8").splitlines()][1:]
    ok=[e for e in entries if e["result"] is not None]
    complete=("".join(e["arm"] for e in ok)=="W"+order and
              [e["seq"] for e in ok]==list(range(len(order)+1)) and
              len({e["result"]["seed"] for e in ok})==1)
    title="COMPLETA" if complete else "INCOMPLETA — sem comparação"
    text=[title+f" | {len(entries)} tentativas registradas, {len(ok)} válidas incluindo aquecimento"]
    for e in entries:
        v=e["result"]
        label=f"{e['seq']} {e['arm']}"+(" aquecimento" if e["seq"]==0 else "")
        if not v:
            text.append(f"{label} rejeitada por {e['reason']} ({e['name']})")
            continue
        r=v["route"]
        text.append(f"{label} | {r['fps']:.2f} FPS | >33,33 {r['late_pct']:.1f}% | >25 {r['over25_pct']:.1f}% | "
                    f"p95/p99 {r['p95']:.2f}/{r['p99']:.2f} ms | >100/500/1000 {r['gt100']}/{r['gt500']}/{r['gt1000']} | "
                    f"janelas <30 {r['window_under30_pct']:.1f}% | com aproximação >100 {v['with_approach']['gt100']} | "
                    f"GPU {v['gpu']:.2f} sem envio {v['notSent']:.2f} prep {v['prep']:.2f} execute {v['execute']:.2f} ms | "
                    f"draws {v['draws']:.0f} | VRAM {v['vram_peak']} MiB")
        if "phases" in v:
            parts=v["phases"]
            top=sorted(parts["ms"].items(),key=lambda kv:-kv[1])[:5]
            text.append(f"  sondagem de {parts['submissions']} submissões, ms/quadro — "+", ".join(f"{k} {n:.2f}" for k,n in top))
        if v["join"] is not None:
            text.append(f"  pendentes {v['pending']:.2f} na entrega, {v['at_worker']:.2f} na retirada, junção {v['join']:.3f} ms")
        if v["present"] is not None:
            text.append(f"  esperas em ms — present {v['present']:.3f}, fence {v['fence']:.3f}, fila cheia {v['full']:.3f}")
    if complete:
        for x,y in (("D","B"),("F","D"),("F","B")):
            def pair(a):
                return [e["result"] for e in ok[1:] if e["arm"]==a]
            for i,(a,b) in enumerate(zip(pair(x),pair(y)),1):
                u,v=a["route"],b["route"]
                text.append(f"{x} − {y} ({i}) | {1000/u['fps']-1000/v['fps']:+.2f} ms | p95 {u['p95']-v['p95']:+.2f} ms | "
                            f"p99 {u['p99']-v['p99']:+.2f} ms | atrasos {u['late_pct']-v['late_pct']:+.2f} pp | "
                            f"sem envio {a['notSent']-b['notSent']:+.2f} ms | draws {a['draws']/b['draws']-1:+.1%}")
    output="\n".join(text)+"\n"
    (root/"resumo.txt").write_text(output,encoding="utf8")
    print(output,flush=True)
    return complete

