import os,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from link_compute import *
@lru_cache(None)
def grroot(stages,mesh,ia,stores):
 places=b'';allss=[]
 p=[];ranges=[];both=set.intersection(*(set(st[0][2][1]) for st in stages))&{253,254,255} if len(stages)>1 else set()
 used=set()
 def add(kind,a,b,c,vis):
    t=Params();t.kind=kind;t.args[:]=a,b,c,0;t.visibility=vis;p.append(t)
 for (nd,ss,arr),vis in stages:
    if any(t not in title for t in ss):return None
    if ss:places+=b'sampler places'+word(1)+b''.join(word(title.index(t)) for t in ss)
    for n,t in enumerate(ss):allss.extend((*t,n,0,vis))
    if nd:add(1,0,0,nd,vis)
    for kind,slots in enumerate(arr,2):
        for slot in slots:
            if (kind==4 and slot not in range(248,255)) or (kind==3 and slot==252):
                v=(U*6)(int(kind==4),1,slot,1,2 if kind==4 else 4,0)
                ranges.append(v);ptr=ct.addressof(v)
                add(0,1,0,ptr&0xffffffff,vis);p[-1].args[3]=ptr>>32
            elif kind==3 and slot in both:
                if slot not in used:add(kind,slot,1,2,0);used.add(slot)
            else:
                static=kind==2 or (kind==3 and slot not in (253,254,255) and (248<=slot<252 or not stores))
                add(kind,slot,1,4 if static else 2,vis)
 sm=(U*len(allss))(*allss)
 params=(Params*len(p))(*p)
 flags=0xc00|4|8|16|(2|256 if mesh else (256|512|ia))|(32 if len(stages)==1 else 0)
 desc=Versioned(2,0,len(p),ct.addressof(params) if p else None,len(allss)//13,ct.addressof(sm) if allss else None,flags)
 out=Ptr()
 if serialize(ct.byref(desc),ct.byref(out),None)!=0:return None
 vt=ct.cast(out,ct.POINTER(ct.POINTER(Ptr))).contents
 def call(idx,ret):return ct.WINFUNCTYPE(ret,Ptr)(vt[idx])(out)
 try:
    n=call(4,ct.c_size_t);assert 0<n<1048576
    return ct.string_at(call(3,Ptr),n)+places
 finally:call(2,U)
def graphics():
 mix=json.loads(text('by-crlf.json'))['sant']
 hsh=json.loads(text('builds-crlf.json'))['sant']['host']
 hist=text(B.parent/'first-use-v1.txt').splitlines()[1:];byhist={k:i+1 for i,k in enumerate(hist)}
 seed=text(C/'candidata/first-use-seed.txt').splitlines()[1:];byseed={k:i+1 for i,k in enumerate(seed)}
 quads=set(text(B.parent/'quad-pipelines.txt').splitlines())
 ids=set(hist)|set(seed)|quads
 rep={p.name.split('.')[0] for p in (C/'candidata/bin/shader-replace').glob('*.dxil')}
 guide=text(A/'GUIA-SANT-VI-3ebf188-TRES-PARTIDAS.md')
 wanted=set(re.findall(r'\x60([0-9a-f]{32})\x60',guide))
 known=list(csv.DictReader((S.parent/'pso-20261211/evidence/graphics-join.csv').open()))
 expected={(item['key'],item['blob']) for item in known}
 blobs={p.parent.name+p.name for p in B.glob('??/'+'?'*30)}
 old=set(json.loads(text(A/'inventario-cache.json'))['old'])
 data=(B.parent/'created-shaders.bin').read_bytes();i=8;qs={}
 base=hash3(b'shader-quad-mask.dxil\x00'+word(2)+bytes.fromhex(hsh)+bytes([1,0])+bytes(32))
 while i<len(data):
    n=struct.unpack_from('<I',data,i)[0];i+=4;b=data[i:i+n];i+=n
    sh=hash3(b).hexdigest()[:16]
    qs[sh]=base.copy().update(b).hexdigest()
 @lru_cache(None)
 def stage(sh,quad):
    k=(qs if quad else mix).get(sh)
    if not k:return None
    f=V/k[:2]/k[2:]
    if not f.is_file():return None
    b=f.read_bytes()
    if b[:4]!=b'VSH1' or b[4] not in (4,5,6):return None
    return decode(b[:4]+word(7)+b[8:])
 names=defaultdict(list);rows=[];scope=0;ok=0;bad=0
 with (S.parent/'pso-20261211/metadata/states.tsv').open(encoding='utf8') as f:
    for line in f:
        k,shs,state=line.rstrip('\r\n').split('\t')
        if k not in ids:continue
        shlist=[tuple(z.split(':')) for z in shs.split(',')]
        assert hash3(b''.join((s+h).encode() for s,h in shlist)+state.encode()).hexdigest()[:32]==k
        by=dict(shlist);mesh='mesh' in by;main=by.get('mesh',by.get('vertex'));ps=by.get('pixel')
        if not main:continue
        scope+=1
        for quad in ([False,True] if k in quads and ps else [False]):
            a=stage(main,False);b=stage(ps,quad) if ps else None
            if not a or (ps and not b):continue
            ok+=1
            stereo=((a[0],7 if mesh else 1),)+(((b[0],5),) if b else ())
            found=set()
            for stores in (True,False):
                for inputs in ((False,) if mesh else (False,True)):
                    r=grroot(stereo,mesh,inputs,stores)
                    if not r:continue
                    for kind in ([b'mesh triangles'] if mesh else [b'graphics',b'graphics rectangles zero-gs']):
                        val=hash3(b''.join(u64(len(t))+t for t in [kind,r,a[1],b[1] if b else b'',state.encode()+(b' quad mask' if quad else b'')])).hexdigest()[:32]
                        if val in blobs:found.add(val)
            for val in found:
                row=dict(blob=val,key=k,quad=quad,first=main,pixel=ps,replacement=bool({main,ps}&rep),inHist=byhist.get(k),seed=byseed.get(k))
                rows.append(row);names[val].append(row)
 print('scope',scope,'ready incl quad',ok,'hits',len(rows),'distinct',len(names),'exp',len(expected),'repro',sum((r['key'],r['blob']) in expected for r in rows))
 print('r3',[(k,[(r['inHist'],r['seed'],r['quad']) for r in names[k]]) for k in sorted(names) if k in wanted])
 save('graphics-links.json',dict(sorted(names.items())))
if __name__=='__main__':graphics()

