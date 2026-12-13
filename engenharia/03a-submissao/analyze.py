"""Analyze private s03a TSVs offline. Times in microseconds. No positional phase assignment."""
from pathlib import Path
import argparse, bisect, csv, json, collections as co, statistics, math
from history import stats

E=co.namedtuple('E','kind frame call sub start end tid a b c d e f')
SCOPE={'s_kick','s_async','s_phase','s_phase_submit','s_close','s_job','s_enqueue','s_batch','s_pages','s_bytes','s_external','s_discard'}
EXTRA={'execute','title_signal','title_wait','prepared','gpu_list','gap','present','thin_chunk','send_groups','submit','group','fence'}
def require(ok,msg):
    if not ok: raise ValueError(msg)
def parse(path):
    active=co.deque(); depth=0; sessions=ends=0;seen=set()
    with open(path,'rb') as f:
        require(next(f).split()==b'event frame call submission start_us end_us tid a b c d e f dropped'.split(),'header')
        for n,line in enumerate(f,2):
            fields=line.split()
            require(len(fields)==14 and fields[-1]==b'0' and line.endswith(b'\n'),f'loss/truncation row {n}')
            k=fields[0].decode('ascii')
            if k=='s_invalid':raise ValueError('ring mismatch')
            if k not in EXTRA and not k.startswith('s_'):continue
            if k in ('gpu_list','gap'):continue
            if k=='thin_chunk' and fields[10]==b'0':continue
            x=E(k,*map(int,fields[1:-1]))
            require(x.end>=x.start and x.start>0,f'clock row {n}')
            require(not ends,'events after end')
            if k=='s_session':
                sessions+=1;require((x.a,x.b)==(1,96),'schema')
            if k=='s_end':
                ends+=1;require(x.a==0,'end losses')
            if k=='s_post':
                require(0<=x.b<96 and x.a and x.a not in seen and x.c==len(active)+1,'post depth/id')
                seen.add(x.a);active.append(x)
            if k=='s_take':
                require(bool(active),'unexpected dequeue')
                a=active.popleft()
                require((a.a,a.b,a.d,a.f)==(x.a,x.b,x.d,x.f) and x.c==len(active) and a.start<=x.start,'FIFO mismatch')
            yield x
    require(sessions==ends==1 and k=='s_end','missing session/end or trailing rows')
    require(not active,'unfinished FIFO')
def windows(data):
    # One pass, 2 s of padding on both sides. No imputation across missing borders.
    step=2_000_000;lo=0;buf=[];hi=0
    for x in data:
        if not buf and not lo:lo=(x.end//step)*step
        hi=max(hi,x.end)
        require(x.end>=hi-step,'events out of order by more than padding')
        while hi>=lo+3*step:
            if buf:yield lo,lo+step,buf
            lo+=step;buf=[r for r in buf if r.end>=lo-step]
        buf.append(x)
    while lo<=hi:
        yield lo,lo+step,buf
        lo+=step
def one(arr):
    return arr[0] if len(arr)==1 else None
def gpu_index(path):
    # Cardzones emits landings in multi-second blocks. The TSV timestamp
    # on gpu_list is *report time*. Index by call, never by that timestamp.
    first={}; gaps=co.defaultdict(list)
    with open(path,'rb') as f:
        for line in f:
            if not line.startswith((b'gpu_list\t',b'gap\t')):continue
            t=line.split()
            require(len(t)==14,'truncated GPU record')
            x=E(t[0].decode(),*map(int,t[1:-1]))
            if not x.call or x.b!=0:continue
            if x.kind=='gpu_list':
                if x.c and (x.call not in first or first[x.call].c>x.c):first[x.call]=x
            elif x.f:gaps[x.call].append(x)
    return first,gaps

def analyze_window(lo,hi,buf,gpu):
    calls=co.defaultdict(lambda:co.defaultdict(list));key=co.defaultdict(list);work={};children=co.defaultdict(list)
    members=co.defaultdict(list);clocks=co.defaultdict(list);cpu=co.defaultdict(list);raw=co.defaultdict(list)
    actual=co.defaultdict(list);execs=co.defaultdict(list);attempts=co.defaultdict(list)
    for x in buf:
        if x.call:calls[x.call][x.kind].append(x)
        if x.kind in SCOPE:
            work[x.a]=x;children[x.b].append(x)
        if x.kind in ('s_post','s_take','s_range','s_read','s_front','s_done','s_begin','s_ready','s_service'):
            key[x.kind,x.a].append(x)
        if x.kind=='s_close':key['close',x.d].append(x)
        if x.kind=='s_external':key['external',x.c].append(x)
        if x.kind=='thin_chunk':key['final',x.e].append(x)
        if x.kind=='s_clock' and x.end-x.start<=10 and x.d and x.f:clocks[x.a].append(x)
        if x.kind in ('s_park','s_unmet','s_addr'):raw[x.c].append(x)
        if x.kind in ('s_block','s_register'):cpu[x.c].append(x)
        if x.kind=='s_poll':cpu[x.a].append(x)
        if x.kind=='s_qpass':key['queue_exit',x.f].append(x)
        if x.kind=='s_qwait':cpu[x.b].append(x)
        if x.kind=='s_attempt':attempts[x.tid].append(x)
        if x.kind=='s_member':members[x.call].append(x)
        if x.kind in ('execute','title_signal','title_wait','present'):actual[x.tid].append(x)
    for v in clocks.values():v.sort(key=lambda a:a.b)
    clock_ticks={q:[x.b for x in v] for q,v in clocks.items()}
    def align(q,t):
        v=clocks[q]
        if not v:return None
        i=bisect.bisect_left(clock_ticks[q],t)
        a=min(v[max(0,i-1):i+1],key=lambda a:abs(a.b-t))
        if abs(a.b-t)>a.d:return None
        return round((a.start+a.end)/2+(a.c-a.e)*1e6/a.f+(t-a.b)*1e6/a.d,3)
    def ancestry(k):
        out=[]
        while k in work:
            require(len(out)<64,'parent loop')
            out.append(work[k]);k=work[k].b
        return out
    for events in actual.values():
        events.sort(key=lambda x:(x.start,x.call))
        for i,x in enumerate(events):
            if x.kind!='execute' or not lo<=x.end<hi:continue
            c=calls[x.call];e=one(c['s_exec'])
            r=dict(frame=x.frame,call=x.call,tid=x.tid,enter=x.start,exit=x.end,count=x.b,queue=x.a,
                phase_ids=[],status=[],consumers=[],signal_route=[],pre_us=None)
            if not e:
                r['status'].append('missing_exec_meta');yield r;continue
            r.update(queue_gen=e.b,item=e.c,variant=e.d,token=e.e if e.d else None,flags=e.f if e.d else None)
            post,take,rg,rd=(one(key[k,e.c]) for k in ('s_post','s_take','s_range','s_read'))
            if post and take and rg and rd:
                require(rg[7:]==rd[7:],'slot contents changed')
                if post.d!=x.a or x.tid!=take.tid or take.end>x.start:
                    r['status'].append('unconfirmed_item')
                else:
                    r.update(post=post.start,take=take.start,depth=post.c,slot=post.b,extent=post.f,
                        ring_start=rg.b,capacity=rg.c,post_to_take=take.start-post.start,take_to_exec=x.start-take.start)
                    chain=ancestry(post.e)
                    pages=[s for w in chain for s in children[w.a] if s.kind=='s_pages' and s.end<=post.start]
                    # An explicit kick can post *after* enqueue returned. Only
                    # link its single completed enqueue, never an arbitrary neighbor.
                    mode='nested'
                    if not pages:
                        enq=[s for w in chain if w.kind in ('s_kick','s_phase_submit')
                             for s in children[w.a] if s.kind=='s_enqueue' and s.end<=post.start]
                        if len(enq)==1:
                            pages=[s for s in children[enq[0].a] if s.kind=='s_pages' and s.end<=enq[0].end]
                            mode='same_kick'
                    if len(pages)==1:
                        pg=pages[0]
                        r.update(page_link=mode,page_owner=pg.b)
                        r.update(page_begin=pg.start,page_end=pg.end,pages_us=pg.end-pg.start,
                            page_bytes=sum(z.c for z in children[pg.a] if z.kind=='s_bytes'))
                    elif len(pages)>1:r['status'].append('ambiguous_pages')
                    for name,tid,end,origin in [('post',post.tid,post.start,0x1f645c),('take',take.tid,take.start,0x2481f9d)]:
                        t=max((a.start for a in attempts[tid] if a.a==origin and a.start<=end),default=None)
                        if t is not None:r[name+'_attempt']=t
            else:r['status'].append('unlinked_item')
            ms=sorted(members[x.call],key=lambda z:z.b)
            if [z.b for z in ms]!=list(range(x.b)):r['status'].append('partial_members')
            r['members']=[z.a for z in ms]
            r['external_waits']=[(z.a,v.start,v.end,v.tid) for z in ms for v in key['external',z.a] if v.start<x.start]
            done=[];front=[];final=[];closes=[];phases=set();jobs=set();shapes=[];origins=[]
            for z in ms:
                f,d,t,b,h=(one(key[k,z.a]) for k in ('s_front','s_done','final','s_begin','close'))
                if f and b and f.f==b.b==z.d and b.start<=f.start:
                    front.append(f)
                    for a in ancestry(f.b)+ancestry(b.d):
                        if a.kind=='s_phase':phases.add(a.c)
                        if a.kind=='s_job':jobs.add(a.a)
                    if h and h.c==z.c:closes.append(h)
                    if d:done.append(d.end)
                    if t and t.f==f.c:
                        final.append((t.start-f.start,f.a,t.start))
                        shapes.append((b.c,f.c,t.b,t.c))
                        origins.append([a.c for a in ancestry(f.b) if a.kind=='s_phase'])
            r.update(phase_ids=sorted(phases),job_ids=sorted(jobs),defensive=sum(not z.e for z in ms))
            if len(front)==x.b and front:
                f=max(front,key=lambda v:v.start)
                r.update(last_front=f.start,last_front_gen=f.a,scheduled=f.d,front_to_exec=x.start-f.start)
                if len(closes)==x.b:
                    h=max(closes,key=lambda v:v.end)
                    r.update(last_close=h.end,closer=h.tid,close_gen=h.d)
                if len(done)==x.b:r['last_done']=max(done)
                if len(final)==x.b:
                    r.update(max_final_delay=max(final)[0],last_final_start=max(t for _,_,t in final))
                    r['front_service_delay']=next(dt for dt,k,_ in final if k==f.a)
                    r['last_front_shape']=shapes[next(i for i,z in enumerate(ms) if z.a==f.a)]
                    # Ordered per-member shape and originating phases, independent of
                    # address, token or call ordinal. A close match is still not an ID.
                    r['ordered_shapes']=shapes
                    r['ordered_close_phases']=origins
                    rd=one(key['s_ready',f.a])
                    services=[a for a in key['s_service',f.a] if a.b+1==f.c and a.start>=f.start]
                    if rd and len(services)==1:
                        # Enqueue occurs inside the stamped interval. Service may start
                        # before the poster emits its row. Preserve that uncertainty.
                        r['ready_delay_bounds']=[max(0,services[0].start-rd.end),services[0].start-rd.start]
            else:r['status'].append('incomplete_generation')
            r['groups']=[(v.sub,v.a,v.b,v.c) for v in c['prepared']]
            r['group_members']=[(v.sub,v.a,v.b,v.c,v.d) for v in c['group']]
            r['native_fences']=[(v.sub,v.a,v.b,v.end) for v in c['fence']]
            r['native']=[(v.sub,v.start,v.end,v.b) for v in c['s_native']]
            first=gpu[0].get(x.call)
            if first:
                start=align(first.b,first.c)
                r.update(gpu=start,first_list=first.a,first_submission=first.sub)
                gaps=[z for z in gpu[1].get(x.call,()) if (z.sub,z.a,z.b)==(first.sub,first.a,first.b) and z.f]
                if start is not None and len(gaps)==1:
                    gap=gaps[0];left=start-(gap.c+gap.d)*1e6/gap.f
                    r['pre_us']=round(max(0,min(x.start,start-gap.d*1e6/gap.f)-left),3)
                elif start is not None and not gaps:r['status'].append('no_gap_record')
                else:r['status'].append('clock_or_gap')
            else:r['status'].append('no_gpu')
            if i>=2 and events[i-2].kind=='execute' and events[i-1].kind=='title_signal':
                prev,s=events[i-2:i];sc=calls[s.call];m=one(sc['s_signal']);pub=one(sc['s_publish'])
                pe=one(calls[prev.call]['s_exec'])
                if m and pe and m.a==pe.a==e.a and m.b==pe.b==e.b and prev.end<=s.start<=s.end<=x.start:
                    r.update(prev=prev.call,prev_exit=prev.end,signal=s.call,signal_end=s.end,
                        post_signal_us=x.start-s.end,fence_gen=m.c,value=s.b)
                    r['previous_groups']=[(v.sub,v.a,v.b,v.c) for v in calls[prev.call]['prepared']]
                    r['previous_native']=[(v.sub,v.start,v.end,v.b) for v in calls[prev.call]['s_native']]
                    r['signal_route']=[k for k in ('s_ahead','s_held','s_late','s_immediate') if sc[k]]
                    if pub and (pub.a,pub.b,pub.c)==(s.a,m.c,s.b):
                        r.update(published=pub.end,publish_delta=pub.end-s.end,previous_value=pub.d)
                        for w in cpu[m.c]+raw[pub.e]:
                            if w.kind=='s_poll':
                                if w.b==pub.c and pub.start<=w.start<=x.start:
                                    r.setdefault('observations',[]).append((w.tid,w.start,w.b))
                                continue
                            v=w.c if w.kind=='s_qwait' else w.d
                            if w.kind=='s_qwait':
                                if w.d>=v:continue
                                exit_row=one(key['queue_exit',w.call])
                                if exit_row and exit_row.end<pub.start:continue
                                if pub.d<v<=pub.c and w.start<=pub.end:r.setdefault('queue_passes',[]).append(None if not exit_row else [exit_row.end,exit_row.d,exit_row.e])
                            if not (pub.d<v<=pub.c and w.start<=pub.end):continue
                            if w.end<pub.start and w.kind not in ('s_register','s_qwait'):continue
                            r['consumers'].append((w.kind,w.tid,w.start,w.end,v))
                        r['same_thread_park']=any(k=='s_park' and tid==x.tid and a>=s.end and b<=x.start
                            for k,tid,a,b,v in r['consumers'])
                    else:r['status'].append('missing_publication')
                else:r['status'].append('unpaired_signal')
            yield r
def flush_proof(path):
    import re
    lines=[]
    with open(path,encoding='utf8',errors='replace') as f:
        for line in f:
            if 'Sant-VI timeline end' in line:
                lines.append(re.sub(r'\x1b\[[0-9;]*m','',line))
    require(len(lines)==1 and re.search(r'\blost=0\b',lines[0]) and re.search(r'\bflushed=true\b',lines[0]),'missing/failed timeline flush')
def run(path,dest):
    rows=[];summary=co.Counter();timings=co.defaultdict(list)
    gpu=gpu_index(path)
    from contextlib import closing
    with closing(parse(path)) as events:
        for r in (r for a,b,buf in windows(events) for r in analyze_window(a,b,buf,gpu)):
            summary.update(r['status']);rows.append(r)
            name='unknown' if r['pre_us'] is None else 'gap' if r['pre_us']>0 else 'zero'
            summary[name]+=1
            for k in ('front_to_exec','post_to_take','take_to_exec','pages_us','publish_delta','post_signal_us','pre_us','front_service_delay'):
                if k in r and r[k] is not None:timings[name+'_'+k].append(r[k])
    require(rows,'no execute')
    result=dict(counts=summary,stats={k:stats(a) for k,a in timings.items()},rows=rows)
    with open(dest,'x',encoding='utf8') as f:json.dump(result,f,indent=2)
    return result
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('input');a.add_argument('output')
    a.add_argument('--runtime-log',required=True)
    z=a.parse_args();flush_proof(z.runtime_log);print(run(z.input,z.output)['counts'])
